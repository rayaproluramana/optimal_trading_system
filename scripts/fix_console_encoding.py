#!/usr/bin/env python3
"""
Fix Console Encoding
====================

Fix Windows console encoding issues.

Usage:
    python scripts/fix_console_encoding.py
"""

import argparse
import logging
import os
import sys
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ConsoleEncodingFixer:
    """Console encoding fixer."""
    
    def __init__(self):
        """Initialize console encoding fixer."""
        self.fixes_applied = []
    
    def fix_console_encoding(self) -> bool:
        """Fix console encoding issues."""
        logger.info("Starting console encoding fixes...")
        
        try:
            # Set environment variables for UTF-8
            self._set_utf8_environment()
            
            # Fix Windows console code page
            self._fix_windows_code_page()
            
            # Set Python encoding
            self._set_python_encoding()
            
            # Fix stdout/stderr encoding
            self._fix_stream_encoding()
            
            logger.info("🎉 Console encoding fixes applied successfully")
            logger.info(f"Fixes applied: {', '.join(self.fixes_applied)}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Console encoding fix failed: {e}")
            return False
    
    def _set_utf8_environment(self) -> None:
        """Set UTF-8 environment variables."""
        try:
            os.environ['PYTHONUTF8'] = '1'
            os.environ['PYTHONIOENCODING'] = 'utf-8'
            self.fixes_applied.append("UTF-8 environment variables")
            logger.info("✅ Set UTF-8 environment variables")
        except Exception as e:
            logger.error(f"Failed to set UTF-8 environment: {e}")
    
    def _fix_windows_code_page(self) -> None:
        """Fix Windows console code page."""
        try:
            if sys.platform == "win32":
                import subprocess
                # Set console code page to UTF-8
                subprocess.run(["chcp", "65001"], shell=True, capture_output=True)
                self.fixes_applied.append("Windows code page")
                logger.info("✅ Fixed Windows console code page")
        except Exception as e:
            logger.error(f"Failed to fix Windows code page: {e}")
    
    def _set_python_encoding(self) -> None:
        """Set Python encoding."""
        try:
            # Set default encoding
            import locale
            locale.setlocale(locale.LC_ALL, 'en_US.UTF-8')
            self.fixes_applied.append("Python locale")
            logger.info("✅ Set Python locale")
        except Exception as e:
            logger.warning(f"Could not set Python locale: {e}")
    
    def _fix_stream_encoding(self) -> None:
        """Fix stdout/stderr encoding."""
        try:
            # Reconfigure stdout and stderr with UTF-8
            if hasattr(sys.stdout, 'reconfigure'):
                sys.stdout.reconfigure(encoding='utf-8')
                sys.stderr.reconfigure(encoding='utf-8')
                self.fixes_applied.append("Stream encoding")
                logger.info("✅ Fixed stream encoding")
        except Exception as e:
            logger.warning(f"Could not fix stream encoding: {e}")
    
    def test_encoding(self) -> bool:
        """Test encoding fixes."""
        logger.info("Testing encoding fixes...")
        
        try:
            # Test Unicode characters
            test_strings = [
                "✅ PASS",
                "❌ FAIL", 
                "⚠️ WARNING",
                "🎉 SUCCESS",
                "📊 METRICS",
                "🚀 LAUNCH"
            ]
            
            for test_string in test_strings:
                print(f"Test: {test_string}")
            
            logger.info("✅ Encoding test PASSED")
            return True
            
        except Exception as e:
            logger.error(f"❌ Encoding test FAILED: {e}")
            return False
    
    def create_encoding_script(self, output_path: str = "scripts/set_encoding.bat") -> None:
        """Create a batch script to set encoding."""
        try:
            script_content = """@echo off
REM Set console encoding for Windows
chcp 65001 > nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
echo Console encoding set to UTF-8
"""
            
            script_path = Path(output_path)
            script_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(script_content)
            
            logger.info(f"✅ Created encoding script: {script_path}")
            
        except Exception as e:
            logger.error(f"Failed to create encoding script: {e}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Fix Console Encoding")
    parser.add_argument("--test", action="store_true", help="Test encoding fixes")
    parser.add_argument("--create-script", action="store_true", help="Create encoding script")
    parser.add_argument("--script-path", default="scripts/set_encoding.bat", help="Path for encoding script")
    
    args = parser.parse_args()
    
    try:
        fixer = ConsoleEncodingFixer()
        
        if args.create_script:
            fixer.create_encoding_script(args.script_path)
        
        success = fixer.fix_console_encoding()
        
        if args.test:
            test_success = fixer.test_encoding()
            success = success and test_success
        
        if success:
            logger.info("✅ Console encoding fix PASSED")
            sys.exit(0)
        else:
            logger.error("❌ Console encoding fix FAILED")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"Console encoding fix failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
