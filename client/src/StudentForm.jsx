import { useState } from "react";

const EMPTY = { rollNo: "", name: "", email: "", phone: "", course: "", semester: 1 };

const FIELDS = [
  { name: "rollNo", label: "Roll No", required: true },
  { name: "name", label: "Name", required: true },
  { name: "email", label: "Email", type: "email", required: true },
  { name: "phone", label: "Phone (10 digits)", type: "tel", pattern: "[0-9]{10}" },
  { name: "course", label: "Course", required: true },
  { name: "semester", label: "Semester", type: "number", min: 1, max: 8, required: true },
];

export default function StudentForm({ student, onSave, onCancel }) {
  const [form, setForm] = useState(() => ({ ...EMPTY, ...student }));
  const [saving, setSaving] = useState(false);

  const handleChange = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    const saved = await onSave(form);
    setSaving(false);
    if (saved && !student) setForm(EMPTY);
  };

  return (
    <form className="card form" onSubmit={handleSubmit}>
      <h2>{student ? "Edit student" : "Add student"}</h2>
      <div className="grid">
        {FIELDS.map(({ label, ...field }) => (
          <label key={field.name}>
            {label}
            <input {...field} value={form[field.name]} onChange={handleChange} />
          </label>
        ))}
      </div>
      <div className="actions">
        <button disabled={saving}>{saving ? "Saving..." : student ? "Update" : "Add"}</button>
        {student && (
          <button type="button" className="secondary" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
