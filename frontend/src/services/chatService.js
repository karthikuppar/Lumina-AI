import axios from "axios";

/**
 * Send a chat message (and optional base64-encoded image) to the FastAPI backend.
 *
 * Backend endpoint: POST http://localhost:8080/chat (override via VITE_API_URL)
 * Request payload:  { message: string, image: string | null }
 * Response payload: { reply: string, steps: Array<{ id, status, icon }> }
 */
export const sendChatMessage = async (message, image) => {
  const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8080";

  const { data } = await axios.post(`${API_URL}/chat`, {
    message,
    image,
  });

  return data;
};
