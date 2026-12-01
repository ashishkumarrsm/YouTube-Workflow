const BASE = "/api/students";

async function request(url, options) {
  const res = await fetch(url, { headers: { "Content-Type": "application/json" }, ...options });
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Error(data?.message || "Cannot reach the server");
  return data;
}

export const getStudents = (params) => request(`${BASE}?${new URLSearchParams(params)}`);
export const createStudent = (body) => request(BASE, { method: "POST", body: JSON.stringify(body) });
export const updateStudent = (id, body) => request(`${BASE}/${id}`, { method: "PUT", body: JSON.stringify(body) });
export const deleteStudent = (id) => request(`${BASE}/${id}`, { method: "DELETE" });
