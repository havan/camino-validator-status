#!/bin/bash

# Camino Network Generator Cron Script
# Usage: ./run_generator.sh [API_URL] [TARGET_DIR]
# Example: ./run_generator.sh http://127.0.0.1:9650 /var/www/html/camino-status
# Example crontab entry (every 5 minutes):
# */5 * * * * /path/to/run_generator.sh http://127.0.0.1:9650 /var/www/html/camino-status
#
# This script:
# - Creates a temporary directory for generation (avoids collisions)
# - Runs the generator.py script
# - Copies files to target only if generation succeeds
# - Cleans up the temporary directory after completion
# - Logs all operations to /var/log/generator-cron.log

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GENERATOR_SCRIPT="${SCRIPT_DIR}/generator.py"
TEMP_DIR=""  # Will be set to a random temp directory
OUT_DIR=""   # Will be set to the actual temp output directory
LOG_FILE="/var/log/generator-cron.log"
LOG_DIR="$(dirname "$LOG_FILE")"

# Default values
DEFAULT_API_URL="http://127.0.0.1:9650"
DEFAULT_TARGET_DIR="${TARGET_DIR:-/var/www/html/camino-status}"

# Parse arguments
API_URL="${1:-$DEFAULT_API_URL}"
TARGET_DIR="${2:-$DEFAULT_TARGET_DIR}"

# Colors for terminal output (disabled in cron)
if [ -t 1 ]; then
    RED='\033[0;31m'
    GREEN='\033[0;32m'
    YELLOW='\033[1;33m'
    NC='\033[0m' # No Color
else
    RED=''
    GREEN=''
    YELLOW=''
    NC=''
fi

# Function to log messages
log_message() {
    local level="$1"
    local message="$2"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    
    # Create log directory if it doesn't exist
    if [ ! -d "$LOG_DIR" ]; then
        mkdir -p "$LOG_DIR" 2>/dev/null || {
            # If /var/log is not writable, use local log
            LOG_FILE="${SCRIPT_DIR}/generator-cron.log"
            LOG_DIR="${SCRIPT_DIR}"
        }
    fi
    
    # Log to file
    echo "[$timestamp] [$level] $message" >> "$LOG_FILE" 2>/dev/null || {
        # If log file is not writable, try local directory
        LOG_FILE="${SCRIPT_DIR}/generator-cron.log"
        echo "[$timestamp] [$level] $message" >> "$LOG_FILE"
    }
    
    # Also output to console if running interactively
    if [ -t 1 ]; then
        case "$level" in
            ERROR)
                echo -e "${RED}[$timestamp] [$level] $message${NC}"
                ;;
            SUCCESS)
                echo -e "${GREEN}[$timestamp] [$level] $message${NC}"
                ;;
            INFO)
                echo -e "[$timestamp] [$level] $message"
                ;;
            *)
                echo "[$timestamp] [$level] $message"
                ;;
        esac
    fi
}

# Function to create temporary directory
create_temp_dir() {
    # Try to use mktemp if available
    if command -v mktemp &> /dev/null; then
        TEMP_DIR=$(mktemp -d -t camino-gen-XXXXXX 2>/dev/null) || {
            # Fallback if mktemp fails
            TEMP_DIR="/tmp/camino-gen-$-$(date +%s)-$RANDOM"
            mkdir -p "$TEMP_DIR"
        }
    else
        # Manual temp directory creation if mktemp is not available
        TEMP_DIR="/tmp/camino-gen-$-$(date +%s)-$RANDOM"
        mkdir -p "$TEMP_DIR"
    fi
    
    if [ ! -d "$TEMP_DIR" ]; then
        log_message "ERROR" "Failed to create temporary directory"
        exit 1
    fi
    
    OUT_DIR="$TEMP_DIR/out"
    log_message "INFO" "Created temporary directory: $TEMP_DIR"
    log_message "INFO" "Output directory: $OUT_DIR"
}

# Function to check dependencies
check_dependencies() {
    local missing_deps=()
    
    # Check for Python 3
    if ! command -v python3 &> /dev/null; then
        missing_deps+=("python3")
    fi
    
    # Check for rsync (preferred) or cp
    if ! command -v rsync &> /dev/null && ! command -v cp &> /dev/null; then
        missing_deps+=("rsync or cp")
    fi
    
    # Check if generator script exists
    if [ ! -f "$GENERATOR_SCRIPT" ]; then
        log_message "ERROR" "Generator script not found: $GENERATOR_SCRIPT"
        exit 1
    fi
    
    if [ ${#missing_deps[@]} -ne 0 ]; then
        log_message "ERROR" "Missing dependencies: ${missing_deps[*]}"
        exit 1
    fi
}

# Function to run the generator
run_generator() {
    log_message "INFO" "Starting generator with API URL: $API_URL"
    log_message "INFO" "Target directory: $TARGET_DIR"
    
    # Run the generator script
    cd "$SCRIPT_DIR"
    python3 "$GENERATOR_SCRIPT" --api-url "$API_URL" --output "$OUT_DIR" 2>&1 | while IFS= read -r line; do
        log_message "GENERATOR" "$line"
    done
    
    # Capture the exit code
    local exit_code=${PIPESTATUS[0]}
    
    if [ $exit_code -eq 0 ]; then
        log_message "SUCCESS" "Generator completed successfully"
        return 0
    else
        log_message "ERROR" "Generator failed with exit code: $exit_code"
        log_message "ERROR" "Command: python3 $GENERATOR_SCRIPT --api-url $API_URL --output $OUT_DIR"
        return $exit_code
    fi
}

# Function to copy files to target directory
copy_files() {
    # Check if output directory exists and has content
    if [ ! -d "$OUT_DIR" ]; then
        log_message "ERROR" "Output directory does not exist: $OUT_DIR"
        return 1
    fi
    
    # Check if output directory has the expected structure
    if [ ! -f "$OUT_DIR/index.html" ]; then
        log_message "ERROR" "Generated files not found in output directory"
        return 1
    fi
    
    # Create target directory if it doesn't exist
    if [ ! -d "$TARGET_DIR" ]; then
        log_message "INFO" "Creating target directory: $TARGET_DIR"
        mkdir -p "$TARGET_DIR" || {
            log_message "ERROR" "Failed to create target directory: $TARGET_DIR"
            return 1
        }
    fi
    
    # Check write permissions on target directory
    if [ ! -w "$TARGET_DIR" ]; then
        log_message "ERROR" "No write permission for target directory: $TARGET_DIR"
        return 1
    fi
    
    # Copy files using rsync if available, otherwise use cp
    if command -v rsync &> /dev/null; then
        log_message "INFO" "Copying files using rsync from $OUT_DIR to $TARGET_DIR"
        rsync -av --delete "$OUT_DIR/" "$TARGET_DIR/" >> "$LOG_FILE" 2>&1
        local copy_exit_code=$?
    else
        log_message "INFO" "Copying files using cp from $OUT_DIR to $TARGET_DIR"
        cp -r "$OUT_DIR"/* "$TARGET_DIR/" 2>&1 | while IFS= read -r line; do
            log_message "COPY" "$line"
        done
        local copy_exit_code=${PIPESTATUS[0]}
    fi
    
    if [ $copy_exit_code -eq 0 ]; then
        log_message "SUCCESS" "Files copied successfully from $OUT_DIR to $TARGET_DIR"
        
        # Set appropriate permissions for web server
        if [ -d "$TARGET_DIR" ]; then
            find "$TARGET_DIR" -type f -exec chmod 644 {} \; 2>/dev/null
            find "$TARGET_DIR" -type d -exec chmod 755 {} \; 2>/dev/null
            log_message "INFO" "File permissions updated"
        fi
        
        return 0
    else
        log_message "ERROR" "Failed to copy files from $OUT_DIR to $TARGET_DIR"
        return 1
    fi
}

# Function to clean up
cleanup() {
    if [ -n "$TEMP_DIR" ] && [ -d "$TEMP_DIR" ]; then
        # Safety check: only remove if it's really in a temp location
        case "$TEMP_DIR" in
            /tmp/camino-gen-*|/var/tmp/camino-gen-*)
                log_message "INFO" "Cleaning up temporary directory: $TEMP_DIR"
                rm -rf "$TEMP_DIR"
                ;;
            *)
                log_message "WARNING" "Skipping cleanup of non-temp directory: $TEMP_DIR"
                ;;
        esac
    fi
}

# Main execution
main() {
    log_message "INFO" "=== Starting Camino Generator Cron Job ==="
    
    # Check dependencies
    check_dependencies
    
    # Create temporary directory
    create_temp_dir
    
    # Run the generator
    if run_generator; then
        # If successful, copy files
        if copy_files; then
            log_message "SUCCESS" "=== Job completed successfully ==="
            cleanup
            exit 0
        else
            log_message "ERROR" "=== Job failed during file copy ==="
            cleanup
            exit 2
        fi
    else
        log_message "ERROR" "=== Job failed during generation ==="
        log_message "ERROR" "No files were copied to target directory"
        cleanup
        exit 1
    fi
}

# Trap to ensure cleanup on script termination
trap 'cleanup' EXIT INT TERM HUP

# Run main function
main