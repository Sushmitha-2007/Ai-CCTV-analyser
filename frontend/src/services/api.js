/**
 * EYE Q AI — Centralized API & WebSocket Service
 * Communicates with FastAPI backend through Vite proxy (/api, /ws).
 * Never stores database credentials or third-party API keys.
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

export function getToken() {
  return localStorage.getItem('iq_ai_token');
}

export function setToken(token) {
  if (token) {
    localStorage.setItem('iq_ai_token', token);
  } else {
    localStorage.removeItem('iq_ai_token');
  }
}

export function getClipFilename(pathOrName) {
  if (!pathOrName) return '';
  const parts = String(pathOrName).replace(/\\/g, '/').split('/');
  return parts[parts.length - 1];
}

export function getClipUrl(pathOrName) {
  const fname = getClipFilename(pathOrName);
  return fname ? `${API_BASE}/api/clips/${encodeURIComponent(fname)}` : '';
}

export function getClipMjpegUrl(pathOrName) {
  const fname = getClipFilename(pathOrName);
  return fname ? `${API_BASE}/api/clips/${encodeURIComponent(fname)}/mjpeg` : '';
}

export function getThumbnailUrl(pathOrName) {
  const fname = getClipFilename(pathOrName);
  return fname ? `${API_BASE}/api/thumbnails/${encodeURIComponent(fname)}` : '';
}

export function getMediaUrl(pathOrName) {
  const fname = getClipFilename(pathOrName);
  return fname ? `${API_BASE}/api/media/${encodeURIComponent(fname)}` : '';
}

export function getCameraMjpegUrl(cameraId) {
  return `${API_BASE}/api/cameras/${encodeURIComponent(cameraId)}/stream`;
}

export function getWsUrl(path) {
  if (API_BASE && API_BASE.startsWith('http')) {
    return API_BASE.replace(/^http/, 'ws') + path;
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}${path}`;
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };

  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text || 'Unexpected server response' };
  }

  if (!res.ok) {
    const errMsg = data?.detail || data?.message || `HTTP ${res.status}`;
    throw new Error(errMsg);
  }
  return data;
}

function uploadWithProgress(path, formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE}${path}`);

    const token = getToken();
    if (token) {
      xhr.setRequestHeader('Authorization', `Bearer ${token}`);
    }

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && typeof onProgress === 'function') {
        onProgress(Math.round((evt.loaded / evt.total) * 100));
      }
    };

    xhr.onload = () => {
      let data = {};
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : {};
      } catch {
        data = { detail: xhr.responseText || 'Unexpected upload response' };
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data);
      } else {
        reject(new Error(data?.detail || data?.message || `Upload failed (HTTP ${xhr.status})`));
      }
    };

    xhr.onerror = () => reject(new Error('Network error while uploading file.'));
    xhr.send(formData);
  });
}

export const api = {
  // System & Health
  getHealth: () => request('/api/health'),
  getDbHealth: () => request('/api/health/db'),
  getSystemStatus: () => request('/api/system/status'),
  getSystemLogs: (level = 'ALL', limit = 60) =>
    request(`/api/system/logs?level=${encodeURIComponent(level)}&limit=${limit}`),
  testMongoConnection: (payload) =>
    request('/api/system/test-db', { method: 'POST', body: JSON.stringify(payload) }),

  // Auth & Profile
  login: (email, password) =>
    request('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (payload) =>
    request('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  getMe: () => request('/api/auth/me'),
  updateProfile: (payload) =>
    request('/api/auth/profile', { method: 'PATCH', body: JSON.stringify(payload) }),
  changePassword: (payload) =>
    request('/api/auth/change-password', { method: 'POST', body: JSON.stringify(payload) }),

  // Dashboard
  getDashboardSummary: () => request('/api/dashboard/summary'),

  // Upload Center & My Uploads (Authenticated & Per-User Isolated)
  uploadImage: (file, cameraId = 'CAM-UPLOAD', onProgress) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('camera_id', cameraId);
    return uploadWithProgress('/api/uploads/image', fd, onProgress);
  },
  uploadVideo: (file, cameraId = 'CAM-UPLOAD', onProgress) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('camera_id', cameraId);
    return uploadWithProgress('/api/uploads/video', fd, onProgress);
  },
  getUploads: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== 'ALL') {
        qs.append(k, v);
      }
    });
    return request(`/api/uploads?${qs.toString()}`);
  },
  getUploadStatus: (uploadId) =>
    request(`/api/uploads/${encodeURIComponent(uploadId)}/status`),
  getUploadResults: (uploadId) =>
    request(`/api/uploads/${encodeURIComponent(uploadId)}/results`),
  deleteUpload: (uploadId) =>
    request(`/api/uploads/${encodeURIComponent(uploadId)}`, { method: 'DELETE' }),

  // Cameras & Live Monitoring
  getCameras: () => request('/api/cameras'),
  createCamera: (payload) =>
    request('/api/cameras', { method: 'POST', body: JSON.stringify(payload) }),
  updateCamera: (cameraId, payload) =>
    request(`/api/cameras/${encodeURIComponent(cameraId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteCamera: (cameraId) =>
    request(`/api/cameras/${encodeURIComponent(cameraId)}`, { method: 'DELETE' }),
  probeCamera: (cameraId) =>
    request(`/api/cameras/${encodeURIComponent(cameraId)}/probe`, { method: 'POST' }),
  probeWebcam: () => request('/api/cameras/probe-webcam', { method: 'POST' }),
  getCameraSnapshot: (cameraId) =>
    request(`/api/cameras/${encodeURIComponent(cameraId)}/snapshot`),

  // Events & Incidents
  getEvents: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== 'ALL') {
        qs.append(k, v);
      }
    });
    return request(`/api/events?${qs.toString()}`);
  },
  getEvent: (eventId) => request(`/api/events/${encodeURIComponent(eventId)}`),
  updateEventStatus: (eventId, status, notes = '') =>
    request(`/api/events/${encodeURIComponent(eventId)}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status, notes }),
    }),

  // Natural Language Search
  searchNLP: (query, limit = 12) =>
    request('/api/search', { method: 'POST', body: JSON.stringify({ query, limit }) }),
  getSearchHistory: (limit = 20) => request(`/api/search/history?limit=${limit}`),
  deleteSearchHistory: (queryId) =>
    request(`/api/search/history/${encodeURIComponent(queryId)}`, { method: 'DELETE' }),

  // Video Metadata & Video QA
  getVideos: () => request('/api/videos'),
  analyzeVideo: (file, cameraId = 'CAM-01') => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('camera_id', cameraId);
    return request('/api/videos/analyze', { method: 'POST', body: formData });
  },
  askVideoQuestion: (videoId, prompt) =>
    request('/api/videos/ask', {
      method: 'POST',
      body: JSON.stringify({ video_id: videoId, prompt }),
    }),

  // Alerts & Rules
  getAlerts: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== 'ALL') {
        qs.append(k, v);
      }
    });
    return request(`/api/alerts?${qs.toString()}`);
  },
  updateAlertStatus: (alertId, status, actor) =>
    request(`/api/alerts/${encodeURIComponent(alertId)}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status, actor }),
    }),
  getRules: () => request('/api/rules'),
  createRule: (payload) =>
    request('/api/rules', { method: 'POST', body: JSON.stringify(payload) }),
  updateRule: (ruleId, payload) =>
    request(`/api/rules/${ruleId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteRule: (ruleId) => request(`/api/rules/${ruleId}`, { method: 'DELETE' }),

  // Cases & Reports
  getCases: () => request('/api/cases'),
  createCaseReport: (payload) =>
    request('/api/case/report', { method: 'POST', body: JSON.stringify(payload) }),
  getReportDownloadUrl: (caseId, format = 'html') =>
    `${API_BASE}/api/case/report/${encodeURIComponent(caseId)}/download?format=${format}`,
};
