#!/usr/bin/env python3
"""
Strip Emojis from Logs
======================

Strip emojis from log output to avoid Windows console issues.

Usage:
    your_cmd 2>&1 | python scripts/strip_emojis_from_logs.py
"""

import argparse
import logging
import re
import sys
from typing import TextIO

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class EmojiStripper:
    """Emoji stripper for log output."""
    
    def __init__(self):
        """Initialize emoji stripper."""
        # Common emoji patterns
        self.emoji_patterns = [
            r'[\U0001F600-\U0001F64F]',  # Emoticons
            r'[\U0001F300-\U0001F5FF]',  # Misc Symbols and Pictographs
            r'[\U0001F680-\U0001F6FF]',  # Transport and Map
            r'[\U0001F1E0-\U0001F1FF]',  # Regional indicator symbols
            r'[\U00002600-\U000026FF]',  # Miscellaneous symbols
            r'[\U00002700-\U000027BF]',  # Dingbats
            r'[\U0001F900-\U0001F9FF]',  # Supplemental Symbols and Pictographs
            r'[\U0001FA70-\U0001FAFF]',  # Symbols and Pictographs Extended-A
        ]
        
        # Compile regex pattern
        self.emoji_regex = re.compile('|'.join(self.emoji_patterns))
        
        # Replacement mappings for common emojis
        self.replacements = {
            '✅': '[PASS]',
            '❌': '[FAIL]',
            '⚠️': '[WARNING]',
            '🎉': '[SUCCESS]',
            '📊': '[METRICS]',
            '🚀': '[LAUNCH]',
            '🔍': '[SEARCH]',
            '📈': '[CHART]',
            '📉': '[CHART]',
            '💡': '[IDEA]',
            '🔧': '[TOOL]',
            '📝': '[NOTE]',
            '🎯': '[TARGET]',
            '⚡': '[FAST]',
            '🛡️': '[PROTECT]',
            '🔒': '[LOCK]',
            '🔓': '[UNLOCK]',
            '📋': '[CLIPBOARD]',
            '📁': '[FOLDER]',
            '📄': '[FILE]',
            '🔗': '[LINK]',
            '🌐': '[WEB]',
            '💻': '[COMPUTER]',
            '📱': '[MOBILE]',
            '⌚': '[WATCH]',
            '🎮': '[GAME]',
            '🎵': '[MUSIC]',
            '🎨': '[ART]',
            '🏆': '[TROPHY]',
            '🏅': '[MEDAL]',
            '🎖️': '[MEDAL]',
            '🏁': '[FINISH]',
            '🚦': '[TRAFFIC]',
            '🚨': '[ALERT]',
            '🚩': '[FLAG]',
            '🏴': '[FLAG]',
            '🏳️': '[FLAG]',
            '🔴': '[RED]',
            '🟢': '[GREEN]',
            '🟡': '[YELLOW]',
            '🔵': '[BLUE]',
            '🟣': '[PURPLE]',
            '🟠': '[ORANGE]',
            '⚫': '[BLACK]',
            '⚪': '[WHITE]',
            '🟤': '[BROWN]',
            '🔺': '[TRIANGLE]',
            '🔻': '[TRIANGLE]',
            '🔸': '[DIAMOND]',
            '🔹': '[DIAMOND]',
            '🔶': '[DIAMOND]',
            '🔷': '[DIAMOND]',
            '🔲': '[SQUARE]',
            '🔳': '[SQUARE]',
            '🔴': '[CIRCLE]',
            '🔵': '[CIRCLE]',
            '⚫': '[CIRCLE]',
            '⚪': '[CIRCLE]',
        }
    
    def strip_emojis(self, text: str) -> str:
        """Strip emojis from text."""
        # First, replace known emojis with text equivalents
        for emoji, replacement in self.replacements.items():
            text = text.replace(emoji, replacement)
        
        # Then remove any remaining emojis
        text = self.emoji_regex.sub('', text)
        
        return text
    
    def process_stream(self, input_stream: TextIO, output_stream: TextIO) -> None:
        """Process input stream and write to output stream."""
        try:
            for line in input_stream:
                cleaned_line = self.strip_emojis(line)
                output_stream.write(cleaned_line)
                output_stream.flush()
        except Exception as e:
            logger.error(f"Error processing stream: {e}")
    
    def process_file(self, input_file: str, output_file: str = None) -> bool:
        """Process a file and strip emojis."""
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            cleaned_content = self.strip_emojis(content)
            
            if output_file:
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(cleaned_content)
                logger.info(f"✅ Processed file: {input_file} -> {output_file}")
            else:
                print(cleaned_content)
            
            return True
            
        except Exception as e:
            logger.error(f"Error processing file {input_file}: {e}")
            return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Strip Emojis from Logs")
    parser.add_argument("--input", help="Input file to process")
    parser.add_argument("--output", help="Output file (default: stdout)")
    parser.add_argument("--test", action="store_true", help="Test emoji stripping")
    
    args = parser.parse_args()
    
    try:
        stripper = EmojiStripper()
        
        if args.test:
            # Test emoji stripping
            test_strings = [
                "✅ PASS - Test completed successfully",
                "❌ FAIL - Test failed with error",
                "⚠️ WARNING - This is a warning message",
                "🎉 SUCCESS - Operation completed",
                "📊 METRICS - Performance data available",
                "🚀 LAUNCH - System started",
                "Mixed text with ✅ emojis and ❌ symbols"
            ]
            
            print("Testing emoji stripping:")
            for test_string in test_strings:
                cleaned = stripper.strip_emojis(test_string)
                print(f"Original: {test_string}")
                print(f"Cleaned:  {cleaned}")
                print()
            
            sys.exit(0)
        
        if args.input:
            # Process file
            success = stripper.process_file(args.input, args.output)
            sys.exit(0 if success else 1)
        else:
            # Process stdin
            stripper.process_stream(sys.stdin, sys.stdout)
            sys.exit(0)
            
    except Exception as e:
        logger.error(f"Emoji stripping failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
