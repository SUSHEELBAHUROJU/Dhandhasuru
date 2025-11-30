import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import Layout from './components/Layout';

import Landing from './pages/Landing';
import Login from './pages/auth/Login';
import Register from './pages/auth/Register';

import RetailerDashboard from './pages/retailer/Dashboard';
import RetailerKYC from './pages/retailer/KYC';
import RetailerCredit from './pages/retailer/Credit';
import RetailerInvoices from './pages/retailer/Invoices';
import RetailerPayments from './pages/retailer/Payments';

import SupplierDashboard from './pages/supplier/Dashboard';
import SupplierKYC from './pages/supplier/KYC';
import SupplierInvoices from './pages/supplier/Invoices';
import SupplierGuarantees from './pages/supplier/Guarantees';

import FintechDashboard from './pages/fintech/Dashboard';
import FintechLoans from './pages/fintech/Loans';

import AdminDashboard from './pages/admin/Dashboard';
import AdminUsers from './pages/admin/Users';
import AdminLedger from './pages/admin/Ledger';
import AdminKYC from './pages/admin/KYC';

function RoleRedirect() {
  const { user } = useAuth();
  const role = user?.role?.toLowerCase() || 'retailer';
  return <Navigate to={`/${role}`} replace />;
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          
          <Route path="/dashboard" element={
            <ProtectedRoute>
              <RoleRedirect />
            </ProtectedRoute>
          } />

          <Route path="/retailer" element={
            <ProtectedRoute allowedRoles={['retailer']}>
              <Layout><RetailerDashboard /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/retailer/kyc" element={
            <ProtectedRoute allowedRoles={['retailer']}>
              <Layout><RetailerKYC /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/retailer/credit" element={
            <ProtectedRoute allowedRoles={['retailer']}>
              <Layout><RetailerCredit /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/retailer/invoices" element={
            <ProtectedRoute allowedRoles={['retailer']}>
              <Layout><RetailerInvoices /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/retailer/payments" element={
            <ProtectedRoute allowedRoles={['retailer']}>
              <Layout><RetailerPayments /></Layout>
            </ProtectedRoute>
          } />

          <Route path="/supplier" element={
            <ProtectedRoute allowedRoles={['supplier']}>
              <Layout><SupplierDashboard /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/supplier/kyc" element={
            <ProtectedRoute allowedRoles={['supplier']}>
              <Layout><SupplierKYC /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/supplier/invoices" element={
            <ProtectedRoute allowedRoles={['supplier']}>
              <Layout><SupplierInvoices /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/supplier/invoices/new" element={
            <ProtectedRoute allowedRoles={['supplier']}>
              <Layout><SupplierInvoices /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/supplier/guarantees" element={
            <ProtectedRoute allowedRoles={['supplier']}>
              <Layout><SupplierGuarantees /></Layout>
            </ProtectedRoute>
          } />

          <Route path="/fintech" element={
            <ProtectedRoute allowedRoles={['fintech']}>
              <Layout><FintechDashboard /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/fintech/loans" element={
            <ProtectedRoute allowedRoles={['fintech']}>
              <Layout><FintechLoans /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/fintech/active" element={
            <ProtectedRoute allowedRoles={['fintech']}>
              <Layout><FintechLoans /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/fintech/collections" element={
            <ProtectedRoute allowedRoles={['fintech']}>
              <Layout><FintechLoans /></Layout>
            </ProtectedRoute>
          } />

          <Route path="/admin" element={
            <ProtectedRoute allowedRoles={['admin']}>
              <Layout><AdminDashboard /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/admin/users" element={
            <ProtectedRoute allowedRoles={['admin']}>
              <Layout><AdminUsers /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/admin/kyc" element={
            <ProtectedRoute allowedRoles={['admin']}>
              <Layout><AdminKYC /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/admin/guarantees" element={
            <ProtectedRoute allowedRoles={['admin']}>
              <Layout><AdminDashboard /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/admin/loans" element={
            <ProtectedRoute allowedRoles={['admin']}>
              <Layout><AdminDashboard /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/admin/ledger" element={
            <ProtectedRoute allowedRoles={['admin']}>
              <Layout><AdminLedger /></Layout>
            </ProtectedRoute>
          } />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
