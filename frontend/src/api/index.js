import axios from "axios";
import { API_BASE_URL } from "../config/config";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 300000,
});

export { API_BASE_URL };

export function normalizeError(error, fallback = "请求失败") {
  const d = error?.response?.data?.detail;

  if (Array.isArray(d)) {
    return d.map((x) => x.msg || JSON.stringify(x)).join("；");
  }

  if (typeof d === "string") return d;

  if (d) return JSON.stringify(d);

  return error?.response?.data?.message || error?.message || fallback;
}

export const getHealth = async () => {
  return (await api.get("/api/health")).data;
};

export const getStats = async () => {
  return (await api.get("/api/stats")).data;
};

export const getRagConfig = async () => {
  return (await api.get("/api/rag/config")).data;
};

export const saveRagConfig = async (config) => {
  return (await api.post("/api/rag/config", config)).data;
};

export const listFiles = async () => {
  const data = (await api.get("/api/files")).data;
  return data.files || [];
};

export async function uploadFile(file) {
  const fd = new FormData();
  fd.append("file", file);

  return (
    await api.post("/api/files/upload", fd, {
      headers: {
        "Content-Type": "multipart/form-data",
      },
    })
  ).data;
}

export const parseFile = async (id) => {
  return (await api.post(`/api/files/${id}/parse`)).data;
};

export const chunkFile = async (id) => {
  return (await api.post(`/api/files/${id}/chunk`)).data;
};

export const indexFile = async (id) => {
  return (await api.post(`/api/files/${id}/index`)).data;
};

export const rebuildFile = async (id) => {
  return (await api.post(`/api/files/${id}/rebuild`)).data;
};

export const getFileChunks = async (id) => {
  return (await api.get(`/api/files/${id}/chunks`)).data;
};

export const deleteFile = async (id) => {
  return (await api.delete(`/api/files/${id}`)).data;
};

export const getVectorStats = async () => {
  return (await api.get("/api/vector-store/stats")).data;
};

export async function listVectorItems({ fileId = "", limit = 100, offset = 0 } = {}) {
  const params = {
    limit,
    offset,
  };

  if (fileId) {
    params.file_id = fileId;
  }

  return (await api.get("/api/vector-store/items", { params })).data;
}

export const deleteFileVectors = async (id) => {
  return (await api.delete(`/api/vector-store/files/${id}`)).data;
};

export const deleteChunkVector = async (id) => {
  return (await api.delete(`/api/vector-store/chunks/${id}`)).data;
};

export const clearVectorStore = async () => {
  return (await api.delete("/api/vector-store/clear")).data;
};

export const rebuildVectorStore = async () => {
  return (await api.post("/api/vector-store/rebuild")).data;
};

export async function searchKnowledge(questionOrPayload, topK) {
  let payload;

  if (typeof questionOrPayload === "object" && questionOrPayload !== null) {
    payload = { ...questionOrPayload };
  } else {
    payload = {
      question: questionOrPayload,
    };

    if (topK !== "" && topK !== null && topK !== undefined) {
      payload.top_k = Number(topK);
    }
  }

  return (await api.post("/api/search", payload)).data;
}

export async function chat(questionOrPayload, topK) {
  let payload;

  if (typeof questionOrPayload === "object" && questionOrPayload !== null) {
    payload = { ...questionOrPayload };
  } else {
    payload = {
      question: questionOrPayload,
    };

    if (topK !== "" && topK !== null && topK !== undefined) {
      payload.top_k = Number(topK);
    }
  }

  return (await api.post("/api/chat", payload)).data;
}

export const deleteConversation = async (conversationId) => {
  return (await api.delete(`/api/conversations/${conversationId}`)).data;
};
