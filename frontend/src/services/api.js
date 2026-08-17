/**
 * API client module for communicating with the FastAPI backend.
 */

const BASE_URL = 'http://localhost:8000';

/**
 * Execute a natural language text query.
 * @param {string} query 
 * @returns {Promise<Object>}
 */
export async function executeQuery(query) {
  try {
    const response = await fetch(`${BASE_URL}/query`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ query: query.trim() }),
    });

    const data = await response.json();

    if (!response.ok) {
      const errorDetail = data?.detail || data?.message || `Server returned status ${response.status}`;
      throw new Error(errorDetail);
    }

    return data;
  } catch (err) {
    console.error('API Query Error:', err);
    throw err;
  }
}

/**
 * Execute a voice audio query (WAV/WEBM/MP3 Blob).
 * @param {Blob} audioBlob 
 * @returns {Promise<Object>}
 */
export async function executeAudioQuery(audioBlob) {
  try {
    const formData = new FormData();
    formData.append('file', audioBlob, 'recording.wav');

    const response = await fetch(`${BASE_URL}/query_audio`, {
      method: 'POST',
      body: formData,
    });

    const data = await response.json();

    if (!response.ok) {
      const errorDetail = data?.detail || data?.message || `Audio Query failed with status ${response.status}`;
      throw new Error(errorDetail);
    }

    return data;
  } catch (err) {
    console.error('API Audio Query Error:', err);
    throw err;
  }
}

/**
 * Check backend system health and data source status.
 * @returns {Promise<Object>}
 */
export async function checkSystemHealth() {
  try {
    const response = await fetch(`${BASE_URL}/health`, {
      method: 'GET',
    });
    if (response.ok) {
      return await response.json();
    }
    return { status: 'error', database: 'disconnected', vector_store: 'unknown' };
  } catch (err) {
    return { status: 'offline', database: 'offline', vector_store: 'offline' };
  }
}
