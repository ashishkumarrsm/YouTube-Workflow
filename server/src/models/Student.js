import mongoose from "mongoose";

const studentSchema = new mongoose.Schema(
  {
    rollNo: { type: String, required: [true, "Roll number is required"], unique: true, trim: true },
    name: { type: String, required: [true, "Name is required"], trim: true },
    email: {
      type: String,
      required: [true, "Email is required"],
      trim: true,
      lowercase: true,
      match: [/^[^\s@]+@[^\s@]+\.[^\s@]+$/, "Enter a valid email"],
    },
    phone: {
      type: String,
      trim: true,
      match: [/^\d{10}$/, "Phone must be 10 digits"],
    },
    course: { type: String, required: [true, "Course is required"], trim: true },
    semester: {
      type: Number,
      required: [true, "Semester is required"],
      min: [1, "Semester must be 1 to 8"],
      max: [8, "Semester must be 1 to 8"],
    },
  },
  { timestamps: true }
);

export default mongoose.model("Student", studentSchema);
