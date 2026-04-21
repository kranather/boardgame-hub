# #!/usr/bin/env python3
# """
# Board Game Organizer Backend API Test Suite
# Tests all major API endpoints for functionality and integration
# """

# import requests
# import sys
# import json
# from datetime import datetime, timedelta
# from typing import Dict, List, Optional

# class BoardGameOrganizerTester:
#     def __init__(self, base_url="https://boardgame-social-2.preview.emergentagent.com"):
#         self.base_url = base_url
#         self.token = None
#         self.user_id = None
#         self.tests_run = 0
#         self.tests_passed = 0
#         self.test_results = []
        
#         # Test data storage
#         self.test_user_email = f"test_{datetime.now().strftime('%H%M%S')}@example.com"
#         self.test_user_nickname = f"tester_{datetime.now().strftime('%H%M%S')}"
#         self.test_group_id = None
#         self.test_game_id = None
#         self.test_session_id = None

#     def log_result(self, test_name: str, success: bool, details: str = ""):
#         """Log test result"""
#         self.tests_run += 1
#         if success:
#             self.tests_passed += 1
#             print(f"✅ {test_name}")
#         else:
#             print(f"❌ {test_name} - {details}")
        
#         self.test_results.append({
#             "test": test_name,
#             "success": success,
#             "details": details
#         })

#     def make_request(self, method: str, endpoint: str, data: dict = None, expected_status: int = 200) -> tuple:
#         """Make API request with proper headers"""
#         url = f"{self.base_url}/api{endpoint}"
#         headers = {'Content-Type': 'application/json'}
        
#         if self.token:
#             headers['Authorization'] = f'Bearer {self.token}'
        
#         try:
#             if method == 'GET':
#                 response = requests.get(url, headers=headers, timeout=10)
#             elif method == 'POST':
#                 response = requests.post(url, json=data, headers=headers, timeout=10)
#             elif method == 'PATCH':
#                 response = requests.patch(url, json=data, headers=headers, timeout=10)
#             elif method == 'DELETE':
#                 response = requests.delete(url, headers=headers, timeout=10)
#             else:
#                 return False, {"error": f"Unsupported method: {method}"}
            
#             success = response.status_code == expected_status
#             try:
#                 response_data = response.json()
#             except:
#                 response_data = {"status_code": response.status_code, "text": response.text}
            
#             return success, response_data
            
#         except Exception as e:
#             return False, {"error": str(e)}

#     def test_health_check(self):
#         """Test basic API health"""
#         success, data = self.make_request('GET', '/health')
#         self.log_result("API Health Check", success, 
#                        "" if success else f"Health check failed: {data}")
#         return success

#     def test_user_registration(self):
#         """Test user registration"""
#         user_data = {
#             "email": self.test_user_email,
#             "password": "TestPass123!",
#             "nickname": self.test_user_nickname,
#             "display_name": "Test User"
#         }
        
#         success, data = self.make_request('POST', '/auth/register', user_data)
        
#         if success and 'access_token' in data:
#             self.token = data['access_token']
#             self.user_id = data['user']['id']
#             self.log_result("User Registration", True)
#             return True
#         else:
#             self.log_result("User Registration", False, f"Registration failed: {data}")
#             return False

#     def test_user_login(self):
#         """Test user login"""
#         login_data = {
#             "email": self.test_user_email,
#             "password": "TestPass123!"
#         }
        
#         success, data = self.make_request('POST', '/auth/login', login_data)
        
#         if success and 'access_token' in data:
#             self.token = data['access_token']
#             self.log_result("User Login", True)
#             return True
#         else:
#             self.log_result("User Login", False, f"Login failed: {data}")
#             return False

#     def test_get_user_profile(self):
#         """Test getting user profile"""
#         success, data = self.make_request('GET', '/auth/me')
        
#         if success and 'email' in data:
#             self.log_result("Get User Profile", True)
#             return True
#         else:
#             self.log_result("Get User Profile", False, f"Profile fetch failed: {data}")
#             return False

#     def test_create_playgroup(self):
#         """Test creating a play group"""
#         group_data = {
#             "name": f"Test Group {datetime.now().strftime('%H%M%S')}"
#         }
        
#         success, data = self.make_request('POST', '/playgroups', group_data, 200)
        
#         if success and 'id' in data:
#             self.test_group_id = data['id']
#             self.log_result("Create PlayGroup", True)
#             return True
#         else:
#             self.log_result("Create PlayGroup", False, f"Group creation failed: {data}")
#             return False

#     def test_get_playgroups(self):
#         """Test getting play groups"""
#         success, data = self.make_request('GET', '/playgroups')
        
#         if success and isinstance(data, list):
#             self.log_result("Get PlayGroups", True)
#             return True
#         else:
#             self.log_result("Get PlayGroups", False, f"Groups fetch failed: {data}")
#             return False

#     def test_create_boardgame(self):
#         """Test creating a board game"""
#         game_data = {
#             "canonical_name": f"Test Game {datetime.now().strftime('%H%M%S')}",
#             "min_players": 2,
#             "max_players": 4,
#             "playing_time": 60,
#             "weight": 2.5,
#             "genres": ["Strategy", "Test"],
#             "description": "A test board game"
#         }
        
#         success, data = self.make_request('POST', '/boardgames', game_data, 200)
        
#         if success and 'id' in data:
#             self.test_game_id = data['id']
#             self.log_result("Create BoardGame", True)
#             return True
#         else:
#             self.log_result("Create BoardGame", False, f"Game creation failed: {data}")
#             return False

#     def test_get_boardgames(self):
#         """Test getting board games"""
#         success, data = self.make_request('GET', '/boardgames')
        
#         if success and isinstance(data, list):
#             self.log_result("Get BoardGames", True)
#             return True
#         else:
#             self.log_result("Get BoardGames", False, f"Games fetch failed: {data}")
#             return False

#     def test_get_library(self):
#         """Test getting user library"""
#         success, data = self.make_request('GET', '/library')
        
#         if success and 'games' in data:
#             self.log_result("Get User Library", True)
#             return True
#         else:
#             self.log_result("Get User Library", False, f"Library fetch failed: {data}")
#             return False

#     def test_bgg_search(self):
#         """Test BGG search functionality"""
#         success, data = self.make_request('GET', '/bgg/search?query=Catan')
        
#         if success and isinstance(data, list):
#             self.log_result("BGG Search", True)
#             return True
#         else:
#             self.log_result("BGG Search", False, f"BGG search failed: {data}")
#             return False

#     def test_create_gamesession(self):
#         """Test creating a game session"""
#         if not self.test_group_id or not self.test_game_id:
#             self.log_result("Create GameSession", False, "Missing group or game ID")
#             return False
        
#         session_data = {
#             "play_group_id": self.test_group_id,
#             "date_selection_type": "fixed",
#             "fixed_date": (datetime.now() + timedelta(days=7)).isoformat(),
#             "game_selection_type": "fixed",
#             "fixed_boardgame_id": self.test_game_id,
#             "game_source": "creator"
#         }
        
#         success, data = self.make_request('POST', '/gamesessions', session_data, 200)
        
#         if success and 'id' in data:
#             self.test_session_id = data['id']
#             self.log_result("Create GameSession", True)
#             return True
#         else:
#             self.log_result("Create GameSession", False, f"Session creation failed: {data}")
#             return False

#     def test_get_gamesessions(self):
#         """Test getting game sessions"""
#         success, data = self.make_request('GET', '/gamesessions')
        
#         if success and isinstance(data, list):
#             self.log_result("Get GameSessions", True)
#             return True
#         else:
#             self.log_result("Get GameSessions", False, f"Sessions fetch failed: {data}")
#             return False

#     def test_get_notifications(self):
#         """Test getting notifications"""
#         success, data = self.make_request('GET', '/notifications')
        
#         if success and isinstance(data, list):
#             self.log_result("Get Notifications", True)
#             return True
#         else:
#             self.log_result("Get Notifications", False, f"Notifications fetch failed: {data}")
#             return False

#     def run_all_tests(self):
#         """Run all tests in sequence"""
#         print("🚀 Starting Board Game Organizer API Tests")
#         print(f"📍 Testing against: {self.base_url}")
#         print("=" * 60)
        
#         # Basic connectivity
#         if not self.test_health_check():
#             print("❌ API is not accessible, stopping tests")
#             return False
        
#         # Authentication flow
#         if not self.test_user_registration():
#             print("❌ User registration failed, stopping tests")
#             return False
        
#         if not self.test_get_user_profile():
#             print("❌ User profile access failed")
        
#         # Test login with existing user
#         if not self.test_user_login():
#             print("❌ User login failed")
        
#         # PlayGroups
#         if not self.test_create_playgroup():
#             print("❌ PlayGroup creation failed")
        
#         if not self.test_get_playgroups():
#             print("❌ PlayGroups fetch failed")
        
#         # BoardGames
#         if not self.test_create_boardgame():
#             print("❌ BoardGame creation failed")
        
#         if not self.test_get_boardgames():
#             print("❌ BoardGames fetch failed")
        
#         if not self.test_get_library():
#             print("❌ Library fetch failed")
        
#         # BGG Integration
#         if not self.test_bgg_search():
#             print("❌ BGG search failed")
        
#         # GameSessions
#         if not self.test_create_gamesession():
#             print("❌ GameSession creation failed")
        
#         if not self.test_get_gamesessions():
#             print("❌ GameSessions fetch failed")
        
#         # Notifications
#         if not self.test_get_notifications():
#             print("❌ Notifications fetch failed")
        
#         # Summary
#         print("=" * 60)
#         print(f"📊 Tests completed: {self.tests_passed}/{self.tests_run} passed")
#         success_rate = (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0
#         print(f"📈 Success rate: {success_rate:.1f}%")
        
#         return success_rate > 80

# def main():
#     """Main test execution"""
#     tester = BoardGameOrganizerTester()
#     success = tester.run_all_tests()
    
#     # Save detailed results
#     results = {
#         "timestamp": datetime.now().isoformat(),
#         "total_tests": tester.tests_run,
#         "passed_tests": tester.tests_passed,
#         "success_rate": (tester.tests_passed / tester.tests_run * 100) if tester.tests_run > 0 else 0,
#         "test_details": tester.test_results
#     }
    
#     with open('/app/backend_test_results.json', 'w') as f:
#         json.dump(results, f, indent=2)
    
#     return 0 if success else 1

# if __name__ == "__main__":
#     sys.exit(main())