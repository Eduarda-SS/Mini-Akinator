import React from "react";
import { createRoot } from "react-dom/client";
import AdminAuthGate from "../auth/AdminAuthGate.jsx";
import AnimalAdminPage from "./AnimalAdminPage.jsx";
import "../../../styles/global.css";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <AdminAuthGate>
      <AnimalAdminPage />
    </AdminAuthGate>
  </React.StrictMode>,
);