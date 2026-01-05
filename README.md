# MCP Android Dev Server

A Model Context Protocol (MCP) server for closed-loop Android development with Claude Code. Enables autonomous Android app development through build automation, test execution, APK deployment, and AI-powered UI verification.

## Features

- **Build Automation**: Execute Gradle tasks with intelligent error parsing for Java, Kotlin, and Gradle build failures
- **Test Execution**: Run JUnit tests and parse XML results with detailed failure analysis
- **APK Deployment**: Find and install APKs to Android devices via ADB with automatic activity launching
- **UI Verification**: Capture screenshots and UI hierarchy, analyze with Claude Vision API to verify UI specifications

## Closed-Loop Development Workflow

```
┌─────────────────────────────────────────────────────────────┐
│                      Claude Code                            │
│  (Plans changes, writes code, verifies implementation)      │
└────────┬────────────────────────────────────────────────────┘
         │
         ├──► android_build ──► Gradle ──► Parse errors ──┐
         │                                                  │
         ├──► android_test ──► JUnit ──► Parse results ───┤
         │                                                  │
         ├──► android_deploy ──► ADB ──► Install APK ─────┤
         │                                                  │
         └──► android_verify_ui ──► Screenshot + UI dump ─┤
                                    │                       │
                                    ▼                       │
                           Claude Vision API               │
                                    │                       │
                                    ▼                       │
                           Analyze against spec            │
                                    │                       │
                                    └───────────────────────┘
                                             │
                                             ▼
                              Return structured feedback
                                             │
                                             ▼
                                       Claude Code
                                   (Fixes issues, iterates)
```

## Installation

### Prerequisites

- Node.js >= 18.0.0
- Android SDK with `ANDROID_HOME` environment variable set
- ADB (Android Debug Bridge) in PATH
- Connected Android device or emulator
- Anthropic API key for UI verification

### Install Dependencies

```bash
npm install
```

### Link Globally (Optional)

```bash
npm link
```

## Configuration

### Claude Desktop Configuration

Add to your Claude Desktop configuration file (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "android-dev": {
      "command": "node",
      "args": ["/path/to/mcp-android-dev/index.js"],
      "env": {
        "ANDROID_HOME": "/path/to/Android/Sdk",
        "ANTHROPIC_API_KEY": "your-api-key-here"
      }
    }
  }
}
```

### Environment Variables

- `ANDROID_HOME`: Path to Android SDK (required for builds)
- `ANTHROPIC_API_KEY`: Anthropic API key (required for `android_verify_ui`)

See `claude_desktop_config.example.json` for a complete configuration example.

## Tools

### 1. android_build

Build Android project with Gradle and parse build errors.

**Parameters:**
- `projectDir` (string, required): Path to Android project directory containing `gradlew`
- `tasks` (string, optional): Gradle tasks to run (default: `"assembleDebug"`)

**Returns:**
```json
{
  "success": true,
  "tasks": "assembleDebug",
  "errors": [
    {
      "file": "/path/to/File.java",
      "line": 42,
      "message": "cannot find symbol",
      "type": "java"
    }
  ],
  "errorCount": 0,
  "output": "...last 2000 chars of build output..."
}
```

**Error Types:**
- `java`: Java compilation errors with file and line number
- `kotlin`: Kotlin compilation errors with file, line, and column
- `gradle`: Gradle configuration and build errors

**Example Usage:**
```javascript
// Build debug APK
android_build({
  projectDir: "/path/to/android/project",
  tasks: "assembleDebug"
})

// Clean and build release
android_build({
  projectDir: "/path/to/android/project",
  tasks: "clean assembleRelease"
})
```

### 2. android_test

Run Android tests and parse JUnit XML results.

**Parameters:**
- `projectDir` (string, required): Path to Android project directory
- `tasks` (string, optional): Test tasks to run (default: `"testDebugUnitTest"`)

**Returns:**
```json
{
  "success": true,
  "tasks": "testDebugUnitTest",
  "results": {
    "total": 25,
    "passed": 23,
    "failed": 2,
    "skipped": 0,
    "failures": [
      {
        "test": "com.example.app.ExampleTest.testFeature",
        "message": "expected:<true> but was:<false>",
        "stacktrace": "...",
        "type": "failure"
      }
    ]
  },
  "output": "...last 2000 chars of test output..."
}
```

**Failure Types:**
- `failure`: Assertion failures
- `error`: Runtime errors during test execution

**Example Usage:**
```javascript
// Run unit tests
android_test({
  projectDir: "/path/to/android/project",
  tasks: "testDebugUnitTest"
})

// Run instrumented tests
android_test({
  projectDir: "/path/to/android/project",
  tasks: "connectedAndroidTest"
})
```

### 3. android_deploy

Deploy APK to connected Android device via ADB.

**Parameters:**
- `projectDir` (string, required): Path to Android project directory
- `buildType` (string, optional): Build type to deploy (default: `"debug"`)
- `launchActivity` (string, optional): Activity to launch after installation (e.g., `"com.example.app/.MainActivity"`)

**Returns:**
```json
{
  "success": true,
  "apkPath": "/path/to/app/build/outputs/apk/debug/app-debug.apk",
  "installed": true,
  "launched": true,
  "installOutput": "Success\n",
  "launchOutput": "Starting: Intent { ... }"
}
```

**Example Usage:**
```javascript
// Install debug APK
android_deploy({
  projectDir: "/path/to/android/project",
  buildType: "debug"
})

// Install and launch main activity
android_deploy({
  projectDir: "/path/to/android/project",
  buildType: "debug",
  launchActivity: "com.example.app/.MainActivity"
})
```

### 4. android_verify_ui

Verify Android app UI using Claude Vision API with screenshot and UI hierarchy analysis.

**Parameters:**
- `spec` (string, required): UI specification describing expected elements and behavior
- `deviceId` (string, optional): Device ID for ADB (uses default device if not specified)

**Returns:**
```json
{
  "passes": true,
  "issues": [
    {
      "severity": "warning",
      "element": "Login button",
      "issue": "Button text is truncated on small screens",
      "fix": "Use auto-sizing text or shorter label"
    }
  ],
  "summary": "UI generally matches specification with 1 minor issue",
  "elementCount": 42,
  "screenshotPath": "/tmp/android_screenshot.png"
}
```

**Issue Severities:**
- `critical`: UI completely fails specification
- `warning`: UI mostly works but has issues
- `info`: Minor suggestions for improvement

**Example Usage:**
```javascript
// Verify login screen
android_verify_ui({
  spec: "The login screen should have: 1) Email input field at the top, 2) Password input field below email, 3) 'Login' button below password field, 4) 'Forgot Password' link at the bottom. All elements should be vertically centered and properly aligned."
})

// Verify with specific device
android_verify_ui({
  spec: "Home screen with navigation bar at bottom showing 4 tabs: Home, Search, Favorites, Profile. Currently active tab should be highlighted.",
  deviceId: "emulator-5554"
})
```

## Usage Examples

### Complete Build-Test-Deploy-Verify Workflow

```javascript
// 1. Build the app
const buildResult = await android_build({
  projectDir: "/Users/dev/MyAndroidApp",
  tasks: "assembleDebug"
});

if (!buildResult.success) {
  console.log("Build failed with errors:", buildResult.errors);
  // Claude Code can now fix the errors and retry
}

// 2. Run tests
const testResult = await android_test({
  projectDir: "/Users/dev/MyAndroidApp",
  tasks: "testDebugUnitTest"
});

if (!testResult.success) {
  console.log("Tests failed:", testResult.results.failures);
  // Claude Code can analyze failures and fix issues
}

// 3. Deploy to device
const deployResult = await android_deploy({
  projectDir: "/Users/dev/MyAndroidApp",
  buildType: "debug",
  launchActivity: "com.example.myapp/.MainActivity"
});

console.log("APK installed:", deployResult.installed);

// 4. Verify UI
const uiResult = await android_verify_ui({
  spec: "Main screen should display a welcome message, a list of items with images and titles, and a floating action button in the bottom-right corner."
});

if (!uiResult.passes) {
  console.log("UI issues found:", uiResult.issues);
  // Claude Code can fix UI issues based on feedback
}
```

### Iterative Development Loop

```javascript
// Claude Code can run this loop autonomously:
let buildSuccess = false;
let attempts = 0;
const maxAttempts = 5;

while (!buildSuccess && attempts < maxAttempts) {
  attempts++;

  // Try to build
  const result = await android_build({
    projectDir: "/path/to/project",
    tasks: "assembleDebug"
  });

  if (result.success) {
    buildSuccess = true;
  } else {
    // Parse errors and fix them
    for (const error of result.errors) {
      // Claude Code analyzes error and applies fix
      console.log(`Fixing ${error.type} error in ${error.file}:${error.line}`);
      // ... apply fix ...
    }
  }
}
```

## Error Handling

All tools return structured error information:

```json
{
  "error": "Error message",
  "stack": "Error stack trace"
}
```

The `isError` flag is set to `true` in the response for error cases.

## Requirements

### System Requirements
- Linux, macOS, or Windows with WSL
- Node.js 18 or higher
- 4GB RAM minimum (8GB recommended)

### Android Development Requirements
- Android SDK installed and `ANDROID_HOME` configured
- At least one Android SDK Platform installed (e.g., Android 13/API 33)
- Android Build Tools 30.0.0 or higher
- ADB (Android Debug Bridge) accessible in PATH

### Device Requirements
- USB debugging enabled on physical device, OR
- Android emulator running with AVD configured
- Minimum Android version: API 21 (Android 5.0)

## Troubleshooting

### "gradlew not found"
Ensure `projectDir` points to the root of your Android project (where `gradlew` file is located).

### "ANDROID_HOME not set"
Set the `ANDROID_HOME` environment variable in your MCP server configuration:
```json
{
  "env": {
    "ANDROID_HOME": "/path/to/Android/Sdk"
  }
}
```

### "No devices/emulators found"
Ensure a device is connected or emulator is running:
```bash
adb devices
```

### "ANTHROPIC_API_KEY required"
The `android_verify_ui` tool requires an Anthropic API key. Add it to your environment variables:
```json
{
  "env": {
    "ANTHROPIC_API_KEY": "your-api-key-here"
  }
}
```

### Build errors not parsed correctly
The error parser supports standard Gradle/Java/Kotlin error formats. If errors aren't detected, check that your Gradle output is not suppressed with `--quiet`.

### UI verification fails
- Ensure device screen is on and unlocked
- Check that app is in the foreground
- Verify screenshot was captured successfully at `/tmp/android_screenshot.png`
- Make sure UI specification is clear and specific

## Development

### Running Tests
```bash
npm test
```

### Debugging
Set `DEBUG=mcp:*` environment variable for verbose logging:
```bash
DEBUG=mcp:* node index.js
```

## Architecture

### Core Components
- **MCP Server**: Handles tool registration and request routing
- **Gradle Parser**: Regex-based error extraction for Java/Kotlin/Gradle
- **JUnit Parser**: XML parsing with `xml2js` for test results
- **ADB Interface**: Shell commands for device interaction
- **UI Analyzer**: Claude Vision API integration for UI verification

### Data Flow
1. Claude Code sends tool request via MCP protocol
2. Server executes appropriate Android tooling (Gradle/ADB)
3. Output is parsed into structured JSON
4. Response sent back to Claude Code
5. Claude Code analyzes results and decides next action

## Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## License

MIT License - see LICENSE file for details

## Author

Steffen Zwedler

## Acknowledgments

- Built with [Model Context Protocol SDK](https://github.com/modelcontextprotocol)
- UI analysis powered by [Claude AI](https://anthropic.com/claude)
- Android tooling: Gradle, ADB, Android SDK

## Related Projects

- [Claude Code](https://claude.ai/code) - AI-powered code editor
- [MCP Specification](https://modelcontextprotocol.io) - Model Context Protocol docs
- [Android Developer Guide](https://developer.android.com) - Official Android docs
