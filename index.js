#!/usr/bin/env node

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import Anthropic from '@anthropic-ai/sdk';
import { execSync } from 'child_process';
import { readFileSync, readdirSync, statSync, existsSync } from 'fs';
import { join, dirname } from 'path';
import { parseString } from 'xml2js';
import { promisify } from 'util';
import sharp from 'sharp';

const parseXml = promisify(parseString);

// Initialize Anthropic client for UI verification
const anthropic = new Anthropic({
  apiKey: process.env.ANTHROPIC_API_KEY,
});

/**
 * Parse Gradle build errors from output
 * Handles Java, Kotlin, and Gradle errors with file:line:message format
 */
function parseGradleErrors(output) {
  const errors = [];
  const lines = output.split('\n');

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    // Java errors: /path/to/File.java:123: error: message
    const javaMatch = line.match(/^(.+\.java):(\d+):\s*error:\s*(.+)$/);
    if (javaMatch) {
      errors.push({
        file: javaMatch[1],
        line: parseInt(javaMatch[2]),
        message: javaMatch[3],
        type: 'java',
      });
      continue;
    }

    // Kotlin errors: e: file:///path/to/File.kt:123:45: message
    const kotlinMatch = line.match(/^e:\s*file:\/\/(.+\.kt):(\d+):(\d+):\s*(.+)$/);
    if (kotlinMatch) {
      errors.push({
        file: kotlinMatch[1],
        line: parseInt(kotlinMatch[2]),
        column: parseInt(kotlinMatch[3]),
        message: kotlinMatch[4],
        type: 'kotlin',
      });
      continue;
    }

    // Gradle FAILURE blocks
    if (line.includes('FAILURE:') || line.includes('* What went wrong:')) {
      let errorMessage = line;
      let j = i + 1;
      while (j < lines.length && !lines[j].startsWith('* Try:') && lines[j].trim()) {
        errorMessage += '\n' + lines[j];
        j++;
      }
      errors.push({
        message: errorMessage,
        type: 'gradle',
      });
    }
  }

  return errors;
}

/**
 * Parse JUnit XML test results
 * Traverses build/test-results directories and extracts test failures
 */
async function parseTestResults(projectDir) {
  const results = {
    total: 0,
    passed: 0,
    failed: 0,
    skipped: 0,
    failures: [],
  };

  const testResultsDir = join(projectDir, 'app', 'build', 'test-results');
  if (!existsSync(testResultsDir)) {
    return results;
  }

  // Recursively find all TEST-*.xml files
  function findTestXmlFiles(dir) {
    const files = [];
    try {
      const entries = readdirSync(dir);
      for (const entry of entries) {
        const fullPath = join(dir, entry);
        const stat = statSync(fullPath);
        if (stat.isDirectory()) {
          files.push(...findTestXmlFiles(fullPath));
        } else if (entry.startsWith('TEST-') && entry.endsWith('.xml')) {
          files.push(fullPath);
        }
      }
    } catch (err) {
      // Ignore errors reading directories
    }
    return files;
  }

  const xmlFiles = findTestXmlFiles(testResultsDir);

  for (const xmlFile of xmlFiles) {
    try {
      const xmlContent = readFileSync(xmlFile, 'utf-8');
      const result = await parseXml(xmlContent);

      if (result.testsuite) {
        const suite = result.testsuite;
        const testCount = parseInt(suite.$.tests || '0');
        const failureCount = parseInt(suite.$.failures || '0');
        const errorCount = parseInt(suite.$.errors || '0');
        const skippedCount = parseInt(suite.$.skipped || '0');

        results.total += testCount;
        results.failed += failureCount + errorCount;
        results.skipped += skippedCount;
        results.passed += testCount - failureCount - errorCount - skippedCount;

        // Extract failure details
        if (suite.testcase) {
          for (const testcase of suite.testcase) {
            if (testcase.failure || testcase.error) {
              const failure = testcase.failure?.[0] || testcase.error?.[0];
              results.failures.push({
                test: `${testcase.$.classname}.${testcase.$.name}`,
                message: failure.$.message || '',
                stacktrace: failure._ || '',
                type: testcase.failure ? 'failure' : 'error',
              });
            }
          }
        }
      }
    } catch (err) {
      console.error(`Error parsing test results from ${xmlFile}:`, err.message);
    }
  }

  return results;
}

/**
 * Find APK file in build output directory
 */
function findApk(projectDir, buildType = 'debug') {
  const apkDir = join(projectDir, 'app', 'build', 'outputs', 'apk', buildType);

  if (!existsSync(apkDir)) {
    throw new Error(`APK directory not found: ${apkDir}`);
  }

  const files = readdirSync(apkDir);
  const apkFiles = files.filter(f => f.endsWith('.apk'));

  if (apkFiles.length === 0) {
    throw new Error(`No APK files found in ${apkDir}`);
  }

  // Return the first APK found (or the one without 'unaligned' if multiple)
  const apkFile = apkFiles.find(f => !f.includes('unaligned')) || apkFiles[0];
  return join(apkDir, apkFile);
}

/**
 * Parse UI hierarchy XML and extract relevant elements
 */
async function parseUIHierarchy(xmlContent) {
  const result = await parseXml(xmlContent);
  const elements = [];

  function traverse(node, depth = 0) {
    if (!node) return;

    const attrs = node.$ || {};

    // Extract relevant attributes
    const element = {
      class: attrs.class || '',
      text: attrs.text || '',
      contentDesc: attrs['content-desc'] || '',
      resourceId: attrs['resource-id'] || '',
      bounds: attrs.bounds || '',
      clickable: attrs.clickable === 'true',
      enabled: attrs.enabled === 'true',
      depth,
    };

    // Only include elements that are clickable or have text/description
    if (element.clickable || element.text || element.contentDesc) {
      elements.push(element);
    }

    // Recursively traverse child nodes
    if (node.node) {
      for (const child of node.node) {
        traverse(child, depth + 1);
      }
    }
  }

  if (result.hierarchy?.node) {
    for (const node of result.hierarchy.node) {
      traverse(node);
    }
  }

  return elements;
}

/**
 * Analyze UI with Claude Vision API
 */
async function analyzeUIWithClaude(screenshotBase64, uiElements, spec) {
  const prompt = `You are analyzing an Android app UI to verify it meets the specification.

SPECIFICATION:
${spec}

UI HIERARCHY (clickable and text elements):
${JSON.stringify(uiElements, null, 2)}

Please analyze the screenshot and UI hierarchy to determine if the app meets the specification. Return ONLY a valid JSON object with this exact structure:
{
  "passes": true/false,
  "issues": [
    {
      "severity": "critical/warning/info",
      "element": "description of UI element",
      "issue": "what's wrong",
      "fix": "suggested fix"
    }
  ],
  "summary": "brief summary of findings"
}`;

  try {
    const message = await anthropic.messages.create({
      model: 'claude-3-5-sonnet-20241022',
      max_tokens: 2000,
      messages: [
        {
          role: 'user',
          content: [
            {
              type: 'image',
              source: {
                type: 'base64',
                media_type: 'image/png',
                data: screenshotBase64,
              },
            },
            {
              type: 'text',
              text: prompt,
            },
          ],
        },
      ],
    });

    const responseText = message.content[0].text;

    // Try to extract JSON from the response
    const jsonMatch = responseText.match(/\{[\s\S]*\}/);
    if (jsonMatch) {
      return JSON.parse(jsonMatch[0]);
    }

    throw new Error('Claude response did not contain valid JSON');
  } catch (err) {
    console.error('Error analyzing UI with Claude:', err.message);
    return {
      passes: false,
      issues: [
        {
          severity: 'critical',
          element: 'UI Analysis',
          issue: `Failed to analyze UI: ${err.message}`,
          fix: 'Check ANTHROPIC_API_KEY and try again',
        },
      ],
      summary: 'UI analysis failed',
    };
  }
}

// Create MCP server
const server = new Server(
  {
    name: 'mcp-android-dev',
    version: '1.0.0',
  },
  {
    capabilities: {
      tools: {},
    },
  }
);

// Tool handlers
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      {
        name: 'android_build',
        description:
          'Build Android project with Gradle. Runs gradle tasks and parses errors with file:line:message format.',
        inputSchema: {
          type: 'object',
          properties: {
            projectDir: {
              type: 'string',
              description: 'Path to Android project directory (containing gradlew)',
            },
            tasks: {
              type: 'string',
              description: 'Gradle tasks to run (e.g., "assembleDebug", "clean build")',
              default: 'assembleDebug',
            },
          },
          required: ['projectDir'],
        },
      },
      {
        name: 'android_test',
        description:
          'Run Android tests and parse JUnit XML results. Returns passed/failed counts and failure details.',
        inputSchema: {
          type: 'object',
          properties: {
            projectDir: {
              type: 'string',
              description: 'Path to Android project directory',
            },
            tasks: {
              type: 'string',
              description: 'Test tasks to run (e.g., "testDebugUnitTest")',
              default: 'testDebugUnitTest',
            },
          },
          required: ['projectDir'],
        },
      },
      {
        name: 'android_deploy',
        description:
          'Deploy APK to connected Android device via ADB. Installs APK and optionally launches activity.',
        inputSchema: {
          type: 'object',
          properties: {
            projectDir: {
              type: 'string',
              description: 'Path to Android project directory',
            },
            buildType: {
              type: 'string',
              description: 'Build type (debug/release)',
              default: 'debug',
            },
            launchActivity: {
              type: 'string',
              description: 'Activity to launch after install (e.g., "com.example.app/.MainActivity")',
            },
          },
          required: ['projectDir'],
        },
      },
      {
        name: 'android_verify_ui',
        description:
          'Verify Android app UI using Claude Vision API. Captures screenshot and UI hierarchy, analyzes against specification.',
        inputSchema: {
          type: 'object',
          properties: {
            spec: {
              type: 'string',
              description: 'UI specification to verify against (describe expected UI elements and behavior)',
            },
            deviceId: {
              type: 'string',
              description: 'Device ID for ADB (optional, uses default device if not specified)',
            },
          },
          required: ['spec'],
        },
      },
    ],
  };
});

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    switch (name) {
      case 'android_build': {
        const { projectDir, tasks = 'assembleDebug' } = args;
        const gradlew = join(projectDir, 'gradlew');

        if (!existsSync(gradlew)) {
          throw new Error(`gradlew not found in ${projectDir}`);
        }

        let output = '';
        let success = false;

        try {
          output = execSync(`cd "${projectDir}" && ./gradlew ${tasks}`, {
            encoding: 'utf-8',
            maxBuffer: 10 * 1024 * 1024,
            env: { ...process.env, ANDROID_HOME: process.env.ANDROID_HOME || '' },
          });
          success = true;
        } catch (err) {
          output = err.stdout + '\n' + err.stderr;
          success = false;
        }

        const errors = parseGradleErrors(output);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  success,
                  tasks,
                  errors,
                  errorCount: errors.length,
                  output: output.slice(-2000), // Last 2000 chars of output
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'android_test': {
        const { projectDir, tasks = 'testDebugUnitTest' } = args;
        const gradlew = join(projectDir, 'gradlew');

        if (!existsSync(gradlew)) {
          throw new Error(`gradlew not found in ${projectDir}`);
        }

        let output = '';
        let success = false;

        try {
          output = execSync(`cd "${projectDir}" && ./gradlew ${tasks}`, {
            encoding: 'utf-8',
            maxBuffer: 10 * 1024 * 1024,
            env: { ...process.env, ANDROID_HOME: process.env.ANDROID_HOME || '' },
          });
          success = true;
        } catch (err) {
          output = err.stdout + '\n' + err.stderr;
          success = false;
        }

        const results = await parseTestResults(projectDir);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  success: results.failed === 0,
                  tasks,
                  results,
                  output: output.slice(-2000),
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'android_deploy': {
        const { projectDir, buildType = 'debug', launchActivity } = args;

        // Find APK
        const apkPath = findApk(projectDir, buildType);

        // Install APK
        const adbInstall = `adb install -r "${apkPath}"`;
        let installOutput = '';
        try {
          installOutput = execSync(adbInstall, { encoding: 'utf-8' });
        } catch (err) {
          throw new Error(`APK installation failed: ${err.message}\n${err.stderr}`);
        }

        // Launch activity if specified
        let launchOutput = '';
        if (launchActivity) {
          try {
            launchOutput = execSync(`adb shell am start -n ${launchActivity}`, {
              encoding: 'utf-8',
            });
          } catch (err) {
            console.error('Failed to launch activity:', err.message);
          }
        }

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  success: true,
                  apkPath,
                  installed: installOutput.includes('Success'),
                  launched: launchActivity ? launchOutput.includes('Starting') : false,
                  installOutput,
                  launchOutput,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'android_verify_ui': {
        const { spec, deviceId } = args;

        if (!process.env.ANTHROPIC_API_KEY) {
          throw new Error('ANTHROPIC_API_KEY environment variable is required for UI verification');
        }

        const adbPrefix = deviceId ? `adb -s ${deviceId}` : 'adb';

        // Capture screenshot
        const screenshotPath = '/sdcard/screenshot.png';
        const localScreenshotPath = '/tmp/android_screenshot.png';

        execSync(`${adbPrefix} shell screencap -p ${screenshotPath}`);
        execSync(`${adbPrefix} pull ${screenshotPath} ${localScreenshotPath}`);

        // Capture UI hierarchy
        const uiDumpPath = '/sdcard/window_dump.xml';
        const localUiDumpPath = '/tmp/android_uidump.xml';

        execSync(`${adbPrefix} shell uiautomator dump ${uiDumpPath}`);
        execSync(`${adbPrefix} pull ${uiDumpPath} ${localUiDumpPath}`);

        // Read screenshot and convert to base64
        const screenshotBuffer = readFileSync(localScreenshotPath);
        const screenshotBase64 = screenshotBuffer.toString('base64');

        // Parse UI hierarchy
        const uiXml = readFileSync(localUiDumpPath, 'utf-8');
        const uiElements = await parseUIHierarchy(uiXml);

        // Analyze with Claude
        const analysis = await analyzeUIWithClaude(screenshotBase64, uiElements, spec);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  ...analysis,
                  elementCount: uiElements.length,
                  screenshotPath: localScreenshotPath,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      default:
        throw new Error(`Unknown tool: ${name}`);
    }
  } catch (error) {
    return {
      content: [
        {
          type: 'text',
          text: JSON.stringify(
            {
              error: error.message,
              stack: error.stack,
            },
            null,
            2
          ),
        },
      ],
      isError: true,
    };
  }
});

// Start server
async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error('MCP Android Dev Server running on stdio');
}

main().catch((error) => {
  console.error('Fatal error:', error);
  process.exit(1);
});
