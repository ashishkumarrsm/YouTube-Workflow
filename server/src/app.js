import express from "express";
import cors from "cors";
import students from "./routes/students.js";

const app = express();
app.use(cors({ origin: /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/ }));
app.use(express.json());

app.use("/api/students", students);
app.use((req, res) => res.status(404).json({ message: "Route not found" }));

// Express 5 sends errors from async routes here
app.use((err, req, res, next) => {
  if (err.name === "ValidationError") {
    return res.status(400).json({ message: Object.values(err.errors).map((e) => e.message).join(", ") });
  }
  if (err.code === 11000) return res.status(409).json({ message: "Roll number already exists" });
  if (err.status && err.status < 500) return res.status(err.status).json({ message: "Invalid request" });
  console.error(err);
  res.status(500).json({ message: "Something went wrong" });
});

export default app;
