import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { router } from './router';
import { ToastHost } from './components/common';

const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 5_000 } } });
export default function App() {
  return <QueryClientProvider client={qc}><RouterProvider router={router} /><ToastHost /></QueryClientProvider>;
}
