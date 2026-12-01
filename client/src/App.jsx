import { useCallback, useEffect, useRef, useState } from "react";
import { getStudents, createStudent, updateStudent, deleteStudent } from "./api.js";
import StudentForm from "./StudentForm.jsx";

export default function App() {
  const [data, setData] = useState({ students: [], total: 0, pages: 1, courses: [] });
  const [query, setQuery] = useState({ search: "", course: "", page: 1 });
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const latest = useRef(0);

  const load = useCallback(async () => {
    const id = ++latest.current;
    setLoading(true);
    try {
      const result = await getStudents(query);
      if (id !== latest.current) return; // ignore older responses
      // Go back if the current page no longer exists
      if (query.page > result.pages) return setQuery((q) => ({ ...q, page: result.pages }));
      setData(result);
      setError("");
    } catch (err) {
      if (id === latest.current) setError(err.message);
    } finally {
      if (id === latest.current) setLoading(false);
    }
  }, [query]);

  // Keep a reference to the newest load, so saves reload the current filters
  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
    const timer = setTimeout(load, 300); // wait while the user is typing
    return () => clearTimeout(timer);
  }, [load]);

  const handleSave = async (form) => {
    try {
      if (editing) await updateStudent(editing._id, form);
      else await createStudent(form);
      setEditing(null);
      setError("");
      await loadRef.current();
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  };

  const handleDelete = async (student) => {
    if (!window.confirm(`Delete ${student.name}?`)) return;
    try {
      await deleteStudent(student._id);
      if (editing?._id === student._id) setEditing(null);
      await loadRef.current();
    } catch (err) {
      setError(err.message);
    }
  };

  const changeFilter = (changes) => setQuery({ ...query, page: 1, ...changes });

  return (
    <main>
      <h1>Student Manager</h1>
      {error && <p className="error" role="alert">{error}</p>}

      <StudentForm key={editing?._id || "new"} student={editing} onSave={handleSave} onCancel={() => setEditing(null)} />

      <section className="card">
        <div className="toolbar">
          <input
            aria-label="Search"
            placeholder="Search by name, roll no or email"
            value={query.search}
            onChange={(e) => changeFilter({ search: e.target.value })}
          />
          <select aria-label="Course" value={query.course} onChange={(e) => changeFilter({ course: e.target.value })}>
            <option value="">All courses</option>
            {data.courses.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <span>{loading ? "Loading..." : `${data.total} student(s)`}</span>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Roll No</th><th>Name</th><th>Email</th><th>Phone</th><th>Course</th><th>Sem</th><th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.students.map((s) => (
                <tr key={s._id}>
                  <td>{s.rollNo}</td>
                  <td>{s.name}</td>
                  <td>{s.email}</td>
                  <td>{s.phone || "-"}</td>
                  <td>{s.course}</td>
                  <td>{s.semester}</td>
                  <td className="actions">
                    <button onClick={() => { setEditing(s); window.scrollTo({ top: 0, behavior: "smooth" }); }}>Edit</button>
                    <button className="danger" onClick={() => handleDelete(s)}>Delete</button>
                  </td>
                </tr>
              ))}
              {!loading && data.students.length === 0 && (
                <tr><td colSpan="7">No students found</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="pager">
          <button disabled={query.page <= 1} onClick={() => setQuery({ ...query, page: query.page - 1 })}>Previous</button>
          <span>Page {query.page} of {data.pages}</span>
          <button disabled={query.page >= data.pages} onClick={() => setQuery({ ...query, page: query.page + 1 })}>Next</button>
        </div>
      </section>
    </main>
  );
}
