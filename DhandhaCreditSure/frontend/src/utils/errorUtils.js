export function parseApiError(error) {
  if (!error) return 'An error occurred';
  
  const detail = error.response?.data?.detail;
  
  if (!detail) {
    return error.message || 'An error occurred';
  }
  
  if (typeof detail === 'string') {
    return detail;
  }
  
  if (Array.isArray(detail)) {
    return detail.map(err => {
      if (typeof err === 'string') return err;
      if (err.msg) return err.msg;
      return JSON.stringify(err);
    }).join('. ');
  }
  
  if (typeof detail === 'object') {
    if (detail.msg) return detail.msg;
    if (detail.message) return detail.message;
    return JSON.stringify(detail);
  }
  
  return String(detail);
}
