#!/usr/bin/env python3
"""
Local Security Test Runner
=========================

Quick runner for local testing before CI/CD deployment.
Usage: python run_local_test.py https://your-app.com
"""

import sys
import os
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from security_test_suite import SecurityTestSuite

def main():
    if len(sys.argv) != 2:
        print("Usage: python run_local_test.py <target_url>")
        print("Example: python run_local_test.py https://example.com")
        sys.exit(1)
    
    target_url = sys.argv[1]
    
    print("🔒 Local Security Test Runner")
    print("="*50)
    print(f"Target: {target_url}")
    print()
    
    # Set lenient thresholds for local testing
    os.environ['HIGH_RISK_THRESHOLD'] = '10'  # More lenient locally
    os.environ['MEDIUM_RISK_THRESHOLD'] = '20'
    os.environ['REQUEST_TIMEOUT'] = '10'
    
    # Run tests
    suite = SecurityTestSuite(target_url)
    success = suite.run_comprehensive_tests()
    
    if success:
        print("\n✅ Local security test completed successfully!")
        print("Ready for CI/CD deployment.")
    else:
        print("\n❌ Security issues found.")
        print("Review the security-test-report.json file for details.")
    
    print(f"\n📊 Report saved: security-test-report.json")

if __name__ == '__main__':
    main()