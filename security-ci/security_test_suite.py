#!/usr/bin/env python3
"""
CI/CD Security Testing Suite
==========================

A comprehensive security testing tool for CI/CD pipelines that performs:
- Input field fuzzing (forms, search, login)
- API fuzzing (REST/GraphQL endpoints)
- Header and cookie manipulation
- URL and parameter fuzzing
- Session and state testing

Designed for automated deployment testing with configurable thresholds.
"""

import os
import sys
import json
import time
import random
import string
import requests
import urllib3
from pathlib import Path
from datetime import datetime
from urllib.parse import urljoin, urlparse, parse_qs
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse

# Disable SSL warnings for CI environments
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class SecurityTestSuite:
    def __init__(self, target_url, config=None):
        self.target_url = target_url.rstrip('/')
        self.base_url = f"{urlparse(target_url).scheme}://{urlparse(target_url).netloc}"
        self.config = config or {}
        
        # Initialize session with common headers
        self.session = requests.Session()
        self.session.verify = False
        self.session.timeout = int(os.getenv('REQUEST_TIMEOUT', '10'))
        self.session.headers.update({
            'User-Agent': 'SecurityTestSuite/1.0 (CI/CD Pipeline)',
            'Accept': 'application/json,text/html,*/*',
            'Accept-Language': 'en-US,en;q=0.9'
        })
        
        # Test results storage
        self.vulnerabilities = []
        self.test_results = []
        self.discovered_endpoints = set()
        
        # Fuzzing payloads
        self.payloads = self._load_payloads()
        
        print(f"🔒 Security Test Suite Initialized")
        print(f"Target: {self.target_url}")
        print(f"Base URL: {self.base_url}")
        print(f"Timeout: {self.session.timeout}s")

    def _load_payloads(self):
        """Load fuzzing payloads"""
        return {
            'xss': [
                '<script>alert("XSS")</script>',
                '<img src=x onerror=alert("XSS")>',
                'javascript:alert("XSS")',
                '<svg onload=alert("XSS")>',
                '" onmouseover="alert(\'XSS\')"',
                '<iframe src=javascript:alert("XSS")>',
                '<body onload=alert("XSS")>',
                '<input onfocus=alert("XSS") autofocus>'
            ],
            'sqli': [
                "' OR 1=1--",
                "' UNION SELECT 1,2,3--",
                "'; DROP TABLE users--",
                "' AND 1=CAST((SELECT COUNT(*) FROM information_schema.tables) AS int)--",
                "' OR SLEEP(5)--",
                "' AND (SELECT * FROM (SELECT(SLEEP(5)))a)--",
                "' OR 1=1 LIMIT 1--",
                "admin'--"
            ],
            'nosql': [
                '{"$ne": ""}',
                '{"$gt": ""}',
                '{"$regex": ".*"}',
                '{"$where": "sleep(5000)"}',
                '{"$or": [{"username":"admin"},{"username":"root"}]}'
            ],
            'headers': [
                ('X-Forwarded-For', '127.0.0.1'),
                ('X-Real-IP', '127.0.0.1'),
                ('X-Remote-User', 'admin'),
                ('X-User', 'admin'),
                ('Authorization', 'Bearer admin'),
                ('Authorization', 'Basic YWRtaW46YWRtaW4='),
                ('X-Custom-IP-Authorization', '127.0.0.1'),
                ('X-Forwarded-Host', 'evil.com')
            ],
            'random_strings': self._generate_random_payloads(),
            'boundary_values': [
                '',  # Empty
                '0', '1', '-1',  # Numeric boundaries
                'A' * 1000,  # Long string
                '9' * 100,   # Long number
                '\x00\x01\x02',  # Null bytes
                '../../etc/passwd',  # Path traversal
                '%2e%2e%2f%2e%2e%2f%2e%2e%2fetc%2fpasswd'  # URL encoded
            ]
        }

    def _generate_random_payloads(self):
        """Generate random fuzzing strings"""
        payloads = []
        
        # Random alphanumeric strings
        for length in [10, 50, 100, 500]:
            payloads.append(''.join(random.choices(string.ascii_letters + string.digits, k=length)))
        
        # Random special characters
        special_chars = "!@#$%^&*()_+-=[]{}|;':\",./<>?"
        for length in [10, 25, 50]:
            payloads.append(''.join(random.choices(special_chars, k=length)))
        
        # Unicode characters
        payloads.extend(['测试', 'тест', '🔥💀', '\u0000\u0001', '\ufeff'])
        
        return payloads

    def discover_endpoints(self):
        """Discover application endpoints"""
        print("\n🎯 Discovering endpoints...")
        
        # Add main target
        self.discovered_endpoints.add(self.target_url)
        
        # Common API/web paths
        common_paths = [
            '/api', '/api/v1', '/api/v2', '/rest',
            '/graphql', '/admin', '/login', '/auth',
            '/user', '/users', '/account', '/profile',
            '/search', '/upload', '/download', '/file',
            '/status', '/health', '/info', '/debug',
            '/swagger', '/docs', '/openapi.json'
        ]
        
        # Test common paths
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(self._test_endpoint, urljoin(self.base_url, path)): path 
                      for path in common_paths}
            
            for future in as_completed(futures):
                result = future.result()
                if result:
                    self.discovered_endpoints.add(result)
        
        print(f"✅ Found {len(self.discovered_endpoints)} endpoints")
        return list(self.discovered_endpoints)

    def _test_endpoint(self, url):
        """Test if endpoint exists"""
        try:
            response = self.session.head(url)
            if response.status_code not in [404, 403]:
                print(f"   Found: {url} ({response.status_code})")
                return url
        except:
            pass
        return None

    def fuzz_input_fields(self):
        """Test 1: Input Field Fuzzing"""
        print("\n💉 Testing Input Field Fuzzing...")
        
        vulnerabilities_found = 0
        
        for endpoint in list(self.discovered_endpoints)[:5]:  # Test first 5
            # Common parameter names to fuzz
            param_names = ['q', 'search', 'query', 'username', 'password', 'email', 
                          'id', 'user_id', 'name', 'data', 'input', 'value']
            
            for param in param_names:
                # Test XSS payloads
                for payload in self.payloads['xss'][:5]:
                    if self._test_parameter_injection(endpoint, param, payload, 'XSS'):
                        vulnerabilities_found += 1
                
                # Test SQL injection
                for payload in self.payloads['sqli'][:5]:
                    if self._test_parameter_injection(endpoint, param, payload, 'SQLi'):
                        vulnerabilities_found += 1
                
                # Test boundary values
                for payload in self.payloads['boundary_values'][:3]:
                    if self._test_parameter_injection(endpoint, param, payload, 'Boundary'):
                        vulnerabilities_found += 1
        
        print(f"✅ Input fuzzing completed. Found {vulnerabilities_found} potential issues")
        return vulnerabilities_found

    def _test_parameter_injection(self, endpoint, param, payload, vuln_type):
        """Test parameter injection"""
        try:
            params = {param: payload}
            response = self.session.get(endpoint, params=params)
            
            # Check for vulnerability indicators
            if self._analyze_response_for_vulns(response, payload, vuln_type):
                vuln = {
                    'type': f'{vuln_type} Injection',
                    'endpoint': endpoint,
                    'parameter': param,
                    'payload': payload[:100],  # Truncate long payloads
                    'status_code': response.status_code,
                    'evidence': 'Potential vulnerability detected',
                    'severity': 'High' if vuln_type in ['XSS', 'SQLi'] else 'Medium'
                }
                self.vulnerabilities.append(vuln)
                return True
        except:
            pass
        return False

    def fuzz_api_endpoints(self):
        """Test 2: API Fuzzing"""
        print("\n🔌 Testing API Fuzzing...")
        
        issues_found = 0
        
        for endpoint in self.discovered_endpoints:
            # Test different HTTP methods
            methods = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']
            
            for method in methods:
                # Test with malformed JSON
                malformed_payloads = [
                    '{"invalid": json}',
                    '{"test": "' + 'A' * 1000 + '"}',
                    '[]',
                    'null',
                    '{"$ne": ""}',  # NoSQL injection
                ]
                
                for payload in malformed_payloads:
                    try:
                        headers = {'Content-Type': 'application/json'}
                        response = self.session.request(
                            method, endpoint, 
                            data=payload, 
                            headers=headers
                        )
                        
                        # Check for server errors or unexpected responses
                        if response.status_code == 500 or 'error' in response.text.lower():
                            issue = {
                                'type': 'API Error Response',
                                'endpoint': endpoint,
                                'method': method,
                                'payload': payload[:100],
                                'status_code': response.status_code,
                                'severity': 'Medium'
                            }
                            self.vulnerabilities.append(issue)
                            issues_found += 1
                            
                    except:
                        pass
        
        print(f"✅ API fuzzing completed. Found {issues_found} issues")
        return issues_found

    def fuzz_headers_cookies(self):
        """Test 3: Header and Cookie Manipulation"""
        print("\n🍪 Testing Header and Cookie Manipulation...")
        
        issues_found = 0
        
        for endpoint in list(self.discovered_endpoints)[:3]:
            # Test header injection
            for header_name, header_value in self.payloads['headers']:
                try:
                    test_headers = {header_name: header_value}
                    baseline = self.session.get(endpoint)
                    test_response = self.session.get(endpoint, headers=test_headers)
                    
                    # Check if header manipulation changes response
                    if (test_response.status_code != baseline.status_code and 
                        test_response.status_code in [200, 201, 302]):
                        
                        issue = {
                            'type': 'Header Manipulation',
                            'endpoint': endpoint,
                            'header': f'{header_name}: {header_value}',
                            'baseline_status': baseline.status_code,
                            'test_status': test_response.status_code,
                            'severity': 'High' if 'auth' in header_name.lower() else 'Medium'
                        }
                        self.vulnerabilities.append(issue)
                        issues_found += 1
                        
                except:
                    pass
            
            # Test cookie manipulation
            malicious_cookies = [
                {'admin': 'true'},
                {'role': 'administrator'}, 
                {'user_id': '1'},
                {'session': 'admin_session'},
                {'auth': 'bypass'}
            ]
            
            for cookie in malicious_cookies:
                try:
                    baseline = self.session.get(endpoint)
                    test_response = self.session.get(endpoint, cookies=cookie)
                    
                    if (test_response.status_code != baseline.status_code and
                        test_response.status_code in [200, 201, 302]):
                        
                        issue = {
                            'type': 'Cookie Manipulation',
                            'endpoint': endpoint,
                            'cookie': str(cookie),
                            'baseline_status': baseline.status_code,
                            'test_status': test_response.status_code,
                            'severity': 'High'
                        }
                        self.vulnerabilities.append(issue)
                        issues_found += 1
                        
                except:
                    pass
        
        print(f"✅ Header/Cookie testing completed. Found {issues_found} issues")
        return issues_found

    def fuzz_url_parameters(self):
        """Test 4: URL and Parameter Fuzzing"""
        print("\n🔗 Testing URL and Parameter Fuzzing...")
        
        issues_found = 0
        
        for endpoint in list(self.discovered_endpoints)[:3]:
            # Test parameter pollution
            pollution_tests = [
                {'param': 'value1', 'param': 'value2'},  # Same parameter multiple times
                {'id': '1', 'id': '2'},
                {'user': 'admin', 'user': 'guest'}
            ]
            
            for params in pollution_tests:
                try:
                    response = self.session.get(endpoint, params=params)
                    if 'error' in response.text.lower() or response.status_code == 500:
                        issue = {
                            'type': 'Parameter Pollution',
                            'endpoint': endpoint,
                            'parameters': str(params),
                            'status_code': response.status_code,
                            'severity': 'Medium'
                        }
                        self.vulnerabilities.append(issue)
                        issues_found += 1
                except:
                    pass
            
            # Test with random parameter values
            for _ in range(5):  # 5 random tests per endpoint
                random_params = {}
                for param in ['id', 'user', 'search', 'q']:
                    random_params[param] = random.choice(self.payloads['random_strings'])
                
                try:
                    response = self.session.get(endpoint, params=random_params)
                    if response.status_code == 500:
                        issue = {
                            'type': 'Random Parameter Error',
                            'endpoint': endpoint,
                            'parameters': 'Random values caused server error',
                            'status_code': response.status_code,
                            'severity': 'Low'
                        }
                        self.vulnerabilities.append(issue)
                        issues_found += 1
                except:
                    pass
        
        print(f"✅ URL/Parameter fuzzing completed. Found {issues_found} issues")
        return issues_found

    def test_session_state(self):
        """Test 5: Session and State Testing"""
        print("\n🔐 Testing Session and State...")
        
        issues_found = 0
        
        # Test with invalid/expired sessions
        invalid_sessions = [
            {'session_id': 'expired_session'},
            {'token': 'invalid_token'},
            {'auth_token': ''},
            {'csrf_token': 'bypassed'},
            {'session': '../admin'}
        ]
        
        for endpoint in list(self.discovered_endpoints)[:3]:
            for session_data in invalid_sessions:
                try:
                    baseline = self.session.get(endpoint)
                    test_response = self.session.get(endpoint, cookies=session_data)
                    
                    # Check if invalid session provides different access
                    if (test_response.status_code != baseline.status_code and
                        test_response.status_code in [200, 201, 302]):
                        
                        issue = {
                            'type': 'Session Bypass',
                            'endpoint': endpoint,
                            'session_data': str(session_data),
                            'baseline_status': baseline.status_code,
                            'test_status': test_response.status_code,
                            'severity': 'High'
                        }
                        self.vulnerabilities.append(issue)
                        issues_found += 1
                        
                except:
                    pass
        
        print(f"✅ Session testing completed. Found {issues_found} issues")
        return issues_found

    def _analyze_response_for_vulns(self, response, payload, vuln_type):
        """Analyze response for vulnerability indicators"""
        response_text = response.text.lower()
        
        # XSS detection
        if vuln_type == 'XSS':
            if payload.lower() in response_text:
                return True
        
        # SQL injection detection
        elif vuln_type == 'SQLi':
            sql_errors = [
                'sql syntax error', 'mysql_fetch', 'ora-01756',
                'microsoft ole db', 'syntax error', 'sqlite_error'
            ]
            if any(error in response_text for error in sql_errors):
                return True
        
        # General error detection
        if response.status_code == 500:
            return True
            
        return False

    def generate_report(self):
        """Generate comprehensive test report"""
        print("\n📊 Generating security test report...")
        
        # Categorize vulnerabilities by severity
        high_risk = [v for v in self.vulnerabilities if v.get('severity') == 'High']
        medium_risk = [v for v in self.vulnerabilities if v.get('severity') == 'Medium']
        low_risk = [v for v in self.vulnerabilities if v.get('severity') == 'Low']
        
        report = {
            'scan_info': {
                'timestamp': datetime.now().isoformat(),
                'target_url': self.target_url,
                'endpoints_tested': len(self.discovered_endpoints),
                'total_tests': len(self.test_results)
            },
            'summary': {
                'total_vulnerabilities': len(self.vulnerabilities),
                'high_risk': len(high_risk),
                'medium_risk': len(medium_risk),
                'low_risk': len(low_risk)
            },
            'discovered_endpoints': list(self.discovered_endpoints),
            'vulnerabilities': self.vulnerabilities
        }
        
        # Save JSON report
        report_file = 'security-test-report.json'
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"✅ Report saved: {report_file}")
        
        # Print summary
        print(f"\n📈 Test Results Summary:")
        print(f"   🎯 Endpoints tested: {len(self.discovered_endpoints)}")
        print(f"   🚨 Total vulnerabilities: {len(self.vulnerabilities)}")
        print(f"   🔴 High risk: {len(high_risk)}")
        print(f"   🟡 Medium risk: {len(medium_risk)}")
        print(f"   🟢 Low risk: {len(low_risk)}")
        
        return report

    def run_comprehensive_tests(self):
        """Run all security tests"""
        print("🚀 Starting comprehensive security testing...")
        
        try:
            # Phase 1: Discovery
            self.discover_endpoints()
            
            # Phase 2: Core security tests
            self.fuzz_input_fields()
            self.fuzz_api_endpoints()
            self.fuzz_headers_cookies()
            self.fuzz_url_parameters()
            self.test_session_state()
            
            # Phase 3: Report generation
            report = self.generate_report()
            
            # Return success/failure based on findings
            high_threshold = int(os.getenv('HIGH_RISK_THRESHOLD', '0'))
            medium_threshold = int(os.getenv('MEDIUM_RISK_THRESHOLD', '5'))
            
            if report['summary']['high_risk'] > high_threshold:
                print(f"\n❌ FAIL: {report['summary']['high_risk']} high-risk vulnerabilities found (threshold: {high_threshold})")
                return False
            
            if report['summary']['medium_risk'] > medium_threshold:
                print(f"\n❌ FAIL: {report['summary']['medium_risk']} medium-risk vulnerabilities found (threshold: {medium_threshold})")
                return False
            
            print(f"\n✅ PASS: Security tests completed within thresholds")
            return True
            
        except Exception as e:
            print(f"\n❌ ERROR: Security testing failed: {e}")
            return False

def main():
    parser = argparse.ArgumentParser(description='CI/CD Security Testing Suite')
    parser.add_argument('--target', required=True, help='Target URL to test')
    parser.add_argument('--timeout', type=int, default=10, help='Request timeout in seconds')
    parser.add_argument('--high-threshold', type=int, default=0, help='High risk vulnerability threshold')
    parser.add_argument('--medium-threshold', type=int, default=5, help='Medium risk vulnerability threshold')
    
    args = parser.parse_args()
    
    # Set environment variables from args
    os.environ['REQUEST_TIMEOUT'] = str(args.timeout)
    os.environ['HIGH_RISK_THRESHOLD'] = str(args.high_threshold)
    os.environ['MEDIUM_RISK_THRESHOLD'] = str(args.medium_threshold)
    
    # Run security tests
    suite = SecurityTestSuite(args.target)
    success = suite.run_comprehensive_tests()
    
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()