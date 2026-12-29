import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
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
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;
