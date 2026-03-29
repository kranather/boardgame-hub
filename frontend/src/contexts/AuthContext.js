import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const API_URL = `${process.env.REACT_APP_BACKEND_URL}/api`;

const AuthContext = createContext(null);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('token'));
  const [loading, setLoading] = useState(true);

  const api = useCallback(() => {
    const instance = axios.create({
      baseURL: API_URL,
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    return instance;
  }, [token]);

  useEffect(() => {
    const initAuth = async () => {
      if (token) {
        try {
          const response = await api().get('/auth/me');
          setUser(response.data);
        } catch (error) {
          console.error('Auth init error:', error);
          localStorage.removeItem('token');
          setToken(null);
          setUser(null);
        }
      }
      setLoading(false);
    };
    initAuth();
  }, [token, api]);

  const login = async (identifier, password) => {
    const response = await api().post('/auth/login', { identifier, password });
    const { access_token, user: userData } = response.data;
    localStorage.setItem('token', access_token);
    setToken(access_token);
    setUser(userData);
    return userData;
  };

  // Used by the Google OAuth callback page: receives an external JWT,
  // fetches the user profile, and updates auth state — all before navigating.
  const loginWithToken = async (externalToken) => {
    localStorage.setItem('token', externalToken);
    setToken(externalToken);
    const response = await axios.get(`${API_URL}/auth/me`, {
      headers: { Authorization: `Bearer ${externalToken}` },
    });
    setUser(response.data);
    return response.data;
  };

  const register = async (email, password, nickname, displayName) => {
    const response = await api().post('/auth/register', {
      email,
      password,
      nickname,
      display_name: displayName || nickname,
    });
    const { access_token, user: userData } = response.data;
    localStorage.setItem('token', access_token);
    setToken(access_token);
    setUser(userData);
    return userData;
  };

  const logout = () => {
    localStorage.removeItem('token');
    setToken(null);
    setUser(null);
  };

  const updateUser = (userData) => {
    setUser(userData);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, loginWithToken, register, logout, updateUser, api }}>
      {children}
    </AuthContext.Provider>
  );
};
