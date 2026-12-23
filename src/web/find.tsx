import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import FindPlaces from "./FindPlaces";
import "./find.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <FindPlaces />
  </StrictMode>,
);
