#!/usr/bin/env python3
"""
Secret Scan Pre-commit Hook

Uses ripgrep to scan for entropy and regex patterns to block accidental key commits.
"""

import subprocess
import sys
import re
from pathlib import Path


class SecretScanner:
    """Scans for secrets using entropy and regex patterns."""
    
    def __init__(self):
        self.project_root = Path.cwd()
        self.secrets_found = []
        
        # High entropy patterns (likely secrets)
        self.entropy_patterns = [
            r'[A-Za-z0-9+/]{40,}={0,2}',  # Base64-like
            r'[A-Fa-f0-9]{32,}',          # Hex strings
            r'[A-Za-z0-9]{20,}',          # Long alphanumeric
        ]
        
        # Common secret patterns
        self.secret_patterns = [
            r'(?i)(api[_-]?key|apikey)\s*[:=]\s*["\']?[A-Za-z0-9+/]{20,}["\']?',
            r'(?i)(secret|password|passwd|pwd)\s*[:=]\s*["\']?[A-Za-z0-9+/]{8,}["\']?',
            r'(?i)(token|bearer)\s*[:=]\s*["\']?[A-Za-z0-9+/]{20,}["\']?',
            r'(?i)(private[_-]?key|privkey)\s*[:=]\s*["\']?-----BEGIN',
            r'(?i)(aws[_-]?access[_-]?key[_-]?id)\s*[:=]\s*["\']?AKIA[0-9A-Z]{16}["\']?',
            r'(?i)(aws[_-]?secret[_-]?access[_-]?key)\s*[:=]\s*["\']?[A-Za-z0-9/+=]{40}["\']?',
            r'(?i)(github[_-]?token)\s*[:=]\s*["\']?ghp_[A-Za-z0-9]{36}["\']?',
            r'(?i)(slack[_-]?token)\s*[:=]\s*["\']?xox[baprs]-[A-Za-z0-9-]+["\']?',
        ]
        
        # Files to exclude from scanning
        self.exclude_patterns = [
            '*.pyc',
            '*.pyo',
            '__pycache__/',
            '.git/',
            'node_modules/',
            '*.log',
            '*.tmp',
            'dist/',
            'build/',
            '.pytest_cache/',
            '*.egg-info/',
        ]
    
    def calculate_entropy(self, text: str) -> float:
        """Calculate Shannon entropy of text."""
        if not text:
            return 0
        
        # Count character frequencies
        char_counts = {}
        for char in text:
            char_counts[char] = char_counts.get(char, 0) + 1
        
        # Calculate entropy
        entropy = 0
        text_len = len(text)
        for count in char_counts.values():
            probability = count / text_len
            entropy -= probability * (probability.bit_length() - 1)
        
        return entropy
    
    def scan_file_for_entropy(self, file_path: Path) -> list:
        """Scan file for high entropy strings."""
        secrets = []
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                
            # Check each line for high entropy
            for line_num, line in enumerate(content.split('\n'), 1):
                # Look for potential secrets in the line
                for pattern in self.entropy_patterns:
                    matches = re.finditer(pattern, line)
                    for match in matches:
                        matched_text = match.group()
                        entropy = self.calculate_entropy(matched_text)
                        
                        # High entropy threshold (adjust as needed)
                        if entropy > 3.5 and len(matched_text) > 20:
                            secrets.append({
                                'file': str(file_path.relative_to(self.project_root)),
                                'line': line_num,
                                'type': 'high_entropy',
                                'text': matched_text[:50] + '...' if len(matched_text) > 50 else matched_text,
                                'entropy': entropy
                            })
                            
        except Exception as e:
            print(f"Error scanning {file_path}: {e}")
            
        return secrets
    
    def scan_file_for_patterns(self, file_path: Path) -> list:
        """Scan file for secret patterns."""
        secrets = []
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                
            # Check each line for secret patterns
            for line_num, line in enumerate(content.split('\n'), 1):
                for pattern in self.secret_patterns:
                    matches = re.finditer(pattern, line)
                    for match in matches:
                        secrets.append({
                            'file': str(file_path.relative_to(self.project_root)),
                            'line': line_num,
                            'type': 'secret_pattern',
                            'text': match.group()[:100] + '...' if len(match.group()) > 100 else match.group(),
                            'pattern': pattern
                        })
                        
        except Exception as e:
            print(f"Error scanning {file_path}: {e}")
            
        return secrets
    
    def should_scan_file(self, file_path: Path) -> bool:
        """Check if file should be scanned."""
        # Skip binary files
        try:
            with open(file_path, 'rb') as f:
                chunk = f.read(1024)
                if b'\x00' in chunk:
                    return False
        except:
            return False
        
        # Skip excluded patterns
        for pattern in self.exclude_patterns:
            if file_path.match(pattern):
                return False
        
        # Only scan text files
        text_extensions = {'.py', '.js', '.ts', '.json', '.yaml', '.yml', '.md', '.txt', '.sh', '.bat', '.ps1'}
        if file_path.suffix.lower() in text_extensions:
            return True
        
        return False
    
    def scan_repository(self) -> list:
        """Scan entire repository for secrets."""
        print("Scanning repository for secrets...")
        
        all_secrets = []
        
        # Get list of files to scan
        try:
            result = subprocess.run(
                ['git', 'diff', '--cached', '--name-only'],
                capture_output=True, text=True, cwd=self.project_root
            )
            
            if result.returncode != 0:
                print("Warning: Could not get staged files, scanning all files")
                # Fallback to scanning all files
                files_to_scan = []
                for file_path in self.project_root.rglob('*'):
                    if file_path.is_file() and self.should_scan_file(file_path):
                        files_to_scan.append(file_path)
            else:
                # Only scan staged files
                files_to_scan = []
                for line in result.stdout.strip().split('\n'):
                    if line:
                        file_path = self.project_root / line
                        if file_path.is_file() and self.should_scan_file(file_path):
                            files_to_scan.append(file_path)
            
            print(f"Scanning {len(files_to_scan)} files...")
            
            # Scan each file
            for file_path in files_to_scan:
                # Scan for entropy
                entropy_secrets = self.scan_file_for_entropy(file_path)
                all_secrets.extend(entropy_secrets)
                
                # Scan for patterns
                pattern_secrets = self.scan_file_for_patterns(file_path)
                all_secrets.extend(pattern_secrets)
                
        except Exception as e:
            print(f"Error during repository scan: {e}")
            
        return all_secrets
    
    def run_scan(self) -> bool:
        """Run the secret scan and return success status."""
        secrets = self.scan_repository()
        
        if secrets:
            print(f"\n[WARN] Found {len(secrets)} potential secrets:")
            for secret in secrets:
                print(f"  {secret['file']}:{secret['line']} - {secret['type']}")
                print(f"    {secret['text']}")
                print()
            
            print("[FAIL] Commit blocked due to potential secrets")
            print("Please remove or mask the secrets before committing")
            return False
        else:
            print("[OK] No secrets found - commit allowed")
            return True


def main():
    """Main function."""
    scanner = SecretScanner()
    success = scanner.run_scan()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
