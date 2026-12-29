import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";
import { AdminLoginPage } from "./pages/AdminLoginPage";
import { LandingPage } from "./pages/LandingPage";
import { ReceiptSuccessPage } from "./pages/ReceiptSuccessPage";
import { ReceiptUploadPage } from "./pages/ReceiptUploadPage";
import { RegisterPage } from "./pages/RegisterPage";
import { RegistrationSuccessPage } from "./pages/RegistrationSuccessPage";
import { StatusPage } from "./pages/StatusPage";

export function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/register/success" element={<RegistrationSuccessPage />} />
          <Route path="/status" element={<StatusPage />} />
          <Route path="/receipt-upload" element={<ReceiptUploadPage />} />
          <Route path="/receipt-upload/success" element={<ReceiptSuccessPage />} />
          <Route path="/admin/login" element={<AdminLoginPage />} />
          <Route path="/admin/dashboard" element={<AdminDashboardPage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;
