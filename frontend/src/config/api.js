const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || '';
const API_BASE_URL = rawBaseUrl.trim().replace(/\/+$/, '');

export const API_ENDPOINTS = {
  health: `${API_BASE_URL}/api/health`,
  videoInfo: `${API_BASE_URL}/api/video-info`,
  download: `${API_BASE_URL}/api/download`,
};

export default API_BASE_URL;
