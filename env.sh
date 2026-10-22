# Source this before any REA command: . ./env.sh
export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
export REA_JADX_MCP_JAR="$HOME/.local/share/rea/android/jadx-headless-mcp-0.7.1-all.jar"
export REA_JADX_HEAP_MIB=6144
export REA_JADX_OPERATION_TIMEOUT_MS=600000
export XAPK="/Users/mac/Downloads/com.dafturn.mypertamina-326_arm64-v8a.xapk"
export APK="/Users/mac/Downloads/mypertamina-rea/work/xapk/base.apk"
export PROJECT="/Users/mac/Downloads/mypertamina-rea"
export REA="npx -y rea-agents@6.7.0"
export PATH="$JAVA_HOME/bin:$PATH"
