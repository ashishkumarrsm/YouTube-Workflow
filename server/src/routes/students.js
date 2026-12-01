import { Router } from "express";
import mongoose from "mongoose";
import Student from "../models/Student.js";

const router = Router();
const FIELDS = ["rollNo", "name", "email", "phone", "course", "semester"];

// Only accept known fields from the request body
const pick = (body = {}) =>
  Object.fromEntries(FIELDS.filter((f) => body[f] !== undefined).map((f) => [f, body[f]]));

const escapeRegex = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

router.param("id", (req, res, next, id) => {
  if (!mongoose.isValidObjectId(id)) return res.status(400).json({ message: "Invalid student id" });
  next();
});

// GET /api/students?search=&course=&page=1&limit=10
router.get("/", async (req, res) => {
  const page = Math.max(parseInt(req.query.page, 10) || 1, 1);
  const limit = Math.min(Math.max(parseInt(req.query.limit, 10) || 10, 1), 100);
  const filter = {};

  if (typeof req.query.course === "string" && req.query.course) filter.course = req.query.course;
  if (typeof req.query.search === "string" && req.query.search.trim()) {
    const regex = new RegExp(escapeRegex(req.query.search.trim()), "i");
    filter.$or = [{ name: regex }, { rollNo: regex }, { email: regex }];
  }

  const [students, total, courses] = await Promise.all([
    Student.find(filter).sort({ createdAt: -1 }).skip((page - 1) * limit).limit(limit),
    Student.countDocuments(filter),
    Student.distinct("course"),
  ]);

  res.json({ students, total, page, pages: Math.max(Math.ceil(total / limit), 1), courses });
});

router.get("/:id", async (req, res) => {
  const student = await Student.findById(req.params.id);
  if (!student) return res.status(404).json({ message: "Student not found" });
  res.json(student);
});

router.post("/", async (req, res) => {
  const student = await Student.create(pick(req.body));
  res.status(201).json(student);
});

router.put("/:id", async (req, res) => {
  const student = await Student.findById(req.params.id);
  if (!student) return res.status(404).json({ message: "Student not found" });
  student.set(pick(req.body));
  await student.save(); // runs all schema validators
  res.json(student);
});

router.delete("/:id", async (req, res) => {
  const student = await Student.findByIdAndDelete(req.params.id);
  if (!student) return res.status(404).json({ message: "Student not found" });
  res.json({ message: "Student deleted" });
});

export default router;
