import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import mongoose from "mongoose";
import app from "../src/app.js";
import Student from "../src/models/Student.js";

// Uses a separate test database, which is dropped afterwards
const URI = process.env.TEST_MONGO_URI || "mongodb://127.0.0.1:27017/student_manager_test";
let server, base;

before(async () => {
  await mongoose.connect(URI);
  await mongoose.connection.dropDatabase();
  await Student.init();
  server = app.listen(0);
  base = `http://127.0.0.1:${server.address().port}/api/students`;
});

after(async () => {
  server?.close();
  await mongoose.connection.dropDatabase();
  await mongoose.disconnect();
});

const call = async (method, path = "", body) => {
  const res = await fetch(base + path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  });
  return { status: res.status, data: await res.json() };
};

const sample = { rollNo: "MCA01", name: "Test Student", email: "test@example.com", course: "MCA", semester: 1 };

test("create, list, update and delete a student", async () => {
  const created = await call("POST", "", sample);
  assert.equal(created.status, 201);
  const id = created.data._id;

  const list = await call("GET", "?search=test&course=MCA");
  assert.equal(list.data.total, 1);
  assert.deepEqual(list.data.courses, ["MCA"]);

  const updated = await call("PUT", `/${id}`, { semester: 2 });
  assert.equal(updated.data.semester, 2);
  assert.equal((await call("GET", `/${id}`)).status, 200);

  assert.equal((await call("DELETE", `/${id}`)).status, 200);
  assert.equal((await call("GET", `/${id}`)).status, 404);
});

test("rejects bad input", async () => {
  assert.equal((await call("POST", "", {})).status, 400);
  assert.equal((await call("POST", "", { ...sample, semester: 12 })).status, 400);
  await call("POST", "", sample);
  assert.equal((await call("POST", "", sample)).status, 409);
  assert.equal((await call("GET", "/abc")).status, 400);
  assert.equal((await call("GET", "?search=(")).status, 200);
});
