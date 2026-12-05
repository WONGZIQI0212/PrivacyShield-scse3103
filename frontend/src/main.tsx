import { createRoot } from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import App from "./App";
import "./styles.css";
const router = createBrowserRouter([
  {
    path: "*",
    element: <App />,
    errorElement: (
      <main className="page">
        <h1>Unable to open workspace</h1>
        <p role="alert">
          An unexpected page error occurred. Reload or return to upload.
        </p>
        <a href="/">Return to upload</a>
      </main>
    ),
  },
]);
createRoot(document.getElementById("root")!).render(
  <RouterProvider router={router} />,
);
