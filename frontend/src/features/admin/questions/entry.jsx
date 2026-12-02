import React from "react";
import { createRoot } from "react-dom/client";
import AdminAuthGate from "../auth/AdminAuthGate.jsx";
import QuestionAdminPage from "./QuestionAdminPage.jsx";
import "../../../styles/global.css";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <AdminAuthGate>
      <QuestionAdminPage />
    </AdminAuthGate>
  </React.StrictMode>,
);