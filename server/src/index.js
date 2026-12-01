import "dotenv/config";
import mongoose from "mongoose";
import app from "./app.js";

const PORT = process.env.PORT || 5000;
const MONGO_URI = process.env.MONGO_URI || "mongodb://127.0.0.1:27017/student_manager";

try {
  await mongoose.connect(MONGO_URI);
  // No login in this app, so listen on this computer only
  app.listen(PORT, "127.0.0.1", () => console.log(`API running on http://localhost:${PORT}`));
} catch (err) {
  console.error("MongoDB connection failed:", err.message);
  process.exit(1);
}
