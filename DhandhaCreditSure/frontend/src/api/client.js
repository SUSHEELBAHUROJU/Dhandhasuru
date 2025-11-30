import axios from 'axios';

const API_BASE_URL = '/api/v1';

const client = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

client.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      localStorage.removeItem('user');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export const authApi = {
  login: (email, password) => client.post('/auth/login', { username: email, password }),
  register: (data) => client.post('/auth/register', data),
  getProfile: () => client.get('/auth/me'),
};

export const kycApi = {
  getStatus: () => client.get('/kyc/retailer/status'),
  submitKyc: (data) => client.post('/kyc/retailer/submit', data),
  getDetails: () => client.get('/kyc/retailer/me'),
  onboard: (data) => client.post('/kyc/retailer/onboard', data),
  getRetailers: (params) => client.get('/kyc/retailers', { params }),
  getRetailer: (id) => client.get(`/kyc/retailers/${id}`),
  approveRetailer: (id) => client.post(`/kyc/retailers/${id}/approve`),
  rejectRetailer: (id, reason) => client.post(`/kyc/retailers/${id}/reject`, { rejection_reason: reason }),
  getSupplierStatus: () => client.get('/kyc/supplier/status'),
  submitSupplierKyc: (data) => client.post('/kyc/supplier/submit', data),
  getSupplierDetails: () => client.get('/kyc/supplier/me'),
  onboardSupplier: (data) => client.post('/kyc/supplier/onboard', data),
};

export const creditApi = {
  getMyLimit: () => client.get('/credit/limit/me'),
  getLimit: (retailerId) => client.get(`/credit/limit/${retailerId}`),
  getAllLimits: () => client.get('/credit/limits'),
  calculateScore: (retailerId) => client.post(`/credit/score/${retailerId}`),
  autoScoreAndAssign: (retailerId) => client.post(`/credit/score-and-assign/${retailerId}`),
  assignLimit: (data) => client.post('/credit/limit/assign', data),
  adjustLimit: (data) => client.post('/credit/limit/adjust', data),
  getLimitHistory: (retailerId) => client.get(`/credit/limit/history/${retailerId}`),
};

export const invoiceApi = {
  create: (data, asDraft = false) => client.post(`/invoices?as_draft=${asDraft}`, data),
  getAll: (params) => client.get('/invoices', { params }),
  getById: (id) => client.get(`/invoices/${id}`),
  uploadPod: (id, podUrl) => client.post(`/invoices/${id}/pod`, { pod_url: podUrl }),
  recordPayment: (id, data) => client.post(`/invoices/${id}/payments`, data),
  getPaymentHistory: (id) => client.get(`/invoices/${id}/payments`),
  getStatusHistory: (id) => client.get(`/invoices/${id}/history`),
  getTransitions: (id) => client.get(`/invoices/${id}/transitions`),
  transition: (id, newStatus, reason = null) => client.post(`/invoices/${id}/transition`, { new_status: newStatus, reason }),
  raiseDispute: (id, reason) => client.post(`/invoices/${id}/dispute`, { reason }),
  resolveDispute: (id, resolution, restoreStatus = null) => client.post(`/invoices/${id}/resolve-dispute`, { resolution, restore_to_status: restoreStatus }),
};

export const guaranteeApi = {
  getExposure: (invoiceId) => client.get(`/guarantee/exposure/${invoiceId}`),
  reserveExposure: (invoiceId) => client.post('/guarantee/reserve', { invoice_id: invoiceId }),
  activateGuarantee: (invoiceId, notes = null) => client.post('/guarantee/activate', { invoice_id: invoiceId, notes }),
  triggerDefault: (invoiceId) => client.post(`/guarantee/default/${invoiceId}`),
  getActiveGuarantees: () => client.get('/guarantee/active'),
};

export const loansApi = {
  getAll: () => client.get('/loans/'),
  getById: (id) => client.get(`/loans/${id}`),
  getSchedule: (id) => client.get(`/loans/${id}/schedule`),
  approveLoan: (id) => client.post(`/loans/${id}/approve`),
  rejectLoan: (id, reason) => client.post(`/loans/${id}/reject`, { reason }),
};

export const paymentsApi = {
  payInvoice: (data) => client.post('/payments/invoice', data),
  getAll: (params) => client.get('/payments', { params }),
  getById: (id) => client.get(`/payments/${id}`),
  getSummary: () => client.get('/payments/summary'),
  processSupplierPayout: (supplierId, amount, referenceId, referenceType = 'guarantee_event') => 
    client.post(`/payments/supplier-payout?supplier_id=${supplierId}&amount=${amount}&reference_id=${referenceId}&reference_type=${referenceType}`),
};

export const ledgerApi = {
  getEntries: (params) => client.get('/ledger/', { params }),
  getByReference: (refType, refId) => client.get(`/ledger/${refType}/${refId}`),
};

export const notificationsApi = {
  getMy: () => client.get('/notifications/me'),
  getUnreadCount: () => client.get('/notifications/me/unread-count'),
  markRead: (id) => client.post(`/notifications/${id}/read`),
};

export const adminApi = {
  getDashboard: () => client.get('/admin/dashboard'),
  getUsers: () => client.get('/admin/users'),
  getGuarantees: () => client.get('/admin/guarantees'),
  getLoans: () => client.get('/admin/loans'),
  overrideCredit: (userId, data) => client.post(`/admin/credit-override/${userId}`, data),
  activateUser: (userId) => client.post(`/admin/users/${userId}/activate`),
  deactivateUser: (userId) => client.post(`/admin/users/${userId}/deactivate`),
};

export default client;
