import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { api, getToken, setToken, getWsUrl } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [systemStatus, setSystemStatus] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [liveNotifications, setLiveNotifications] = useState([]);

  const refreshSystemStatus = useCallback(async () => {
    try {
      const status = await api.getSystemStatus();
      setSystemStatus(status);
    } catch {
      setSystemStatus(null);
    }
  }, []);

  useEffect(() => {
    async function init() {
      const token = getToken();
      if (token) {
        try {
          const res = await api.getMe();
          setUser(res.user);
        } catch {
          setToken(null);
          setUser(null);
        }
      }
      await refreshSystemStatus();
      setAuthLoading(false);
    }
    init();
  }, [refreshSystemStatus]);

  // Global WebSocket live hub for real-time alerts & incidents
  useEffect(() => {
    let ws;
    let pingTimer;
    let reconnectTimer;
    let disposed = false;

    function connect() {
      if (disposed) return;
      try {
        ws = new WebSocket(getWsUrl('/ws/live'));
        ws.onopen = () => {
          setWsConnected(true);
          pingTimer = setInterval(() => {
            if (ws && ws.readyState === WebSocket.OPEN) {
              ws.send('ping');
            }
          }, 25000);
        };
        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            if (msg.type && msg.type !== 'pong' && msg.type !== 'connected') {
              setLiveNotifications((prev) => [
                { id: Date.now() + Math.random(), ...msg },
                ...prev.slice(0, 14),
              ]);
            }
          } catch {
            // ignore non-json
          }
        };
        ws.onclose = () => {
          setWsConnected(false);
          clearInterval(pingTimer);
          if (!disposed) {
            reconnectTimer = setTimeout(connect, 4000);
          }
        };
        ws.onerror = () => {
          setWsConnected(false);
        };
      } catch {
        setWsConnected(false);
      }
    }

    connect();
    return () => {
      disposed = true;
      clearInterval(pingTimer);
      clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, []);

  const login = async (email, password) => {
    const res = await api.login(email, password);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  };

  const register = async (payload) => {
    const res = await api.register(payload);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  };

  const logout = () => {
    setToken(null);
    setUser(null);
  };

  const updateUser = (updatedUser) => {
    setUser(updatedUser);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        authLoading,
        login,
        register,
        logout,
        updateUser,
        systemStatus,
        refreshSystemStatus,
        wsConnected,
        liveNotifications,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
