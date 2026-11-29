import { createBrowserRouter, Navigate } from 'react-router-dom';
import { AuthLayout, PatientLayout, StaffLayout } from './layouts';
import { RequireRole, RoleRedirect } from './lib/guards';
import LoginPage from './pages/auth/LoginPage';
import RegisterPage from './pages/auth/RegisterPage';
import { RegisterPatientPage, ScreeningEntryPage, WorkerCasesPage, WorkerHomePage } from './pages/worker';
import { CaseWorkspacePage, ClinicianWorklistPage, ConsultInboxPage, ReferralInboxPage } from './pages/clinician';
import { CoordinatorQueuePage, RecoveryBoardPage } from './pages/coordinator';
import { AccountsPage, AdminDashboardPage, AllCasesPage, BottlenecksPage, EvaluationPage, FairnessPage } from './pages/admin';
import { BarrierFlowPage, BookAppointmentPage, PatientCasePage, PatientConsultPage, PatientHomePage, PatientJourneyPage, PatientSettingsPage } from './pages/patient';
import DemoControlPage from './pages/demo/DemoControlPage';

const staff = (role: any, children: any[]) => ({ element: <RequireRole roles={[role]}><StaffLayout /></RequireRole>, children });
export const router = createBrowserRouter([
  { path: '/', element: <RoleRedirect /> },
  { element: <AuthLayout />, children: [{ path: '/login', element: <LoginPage /> }, { path: '/register', element: <RegisterPage /> }, { path: '/demo', element: <RequireRole roles={['SCREENING_WORKER', 'CLINICIAN', 'COORDINATOR', 'ADMIN', 'PATIENT']}><DemoControlPage /></RequireRole> }] },
  { path: '/worker', ...staff('SCREENING_WORKER', [{ index: true, element: <WorkerHomePage /> }, { path: 'patients/new', element: <RegisterPatientPage /> }, { path: 'screen/:patientId', element: <ScreeningEntryPage /> }, { path: 'cases', element: <WorkerCasesPage /> }]) },
  { path: '/clinician', ...staff('CLINICIAN', [{ index: true, element: <ClinicianWorklistPage /> }, { path: 'cases/:caseId', element: <CaseWorkspacePage /> }, { path: 'consults', element: <ConsultInboxPage /> }, { path: 'referrals', element: <ReferralInboxPage /> }]) },
  { path: '/coordinator', ...staff('COORDINATOR', [{ index: true, element: <CoordinatorQueuePage /> }, { path: 'cases/:caseId', element: <CaseWorkspacePage /> }, { path: 'recovery', element: <RecoveryBoardPage /> }]) },
  { path: '/admin', ...staff('ADMIN', [{ index: true, element: <AdminDashboardPage /> }, { path: 'bottlenecks', element: <BottlenecksPage /> }, { path: 'fairness', element: <FairnessPage /> }, { path: 'evaluation', element: <EvaluationPage /> }, { path: 'cases', element: <AllCasesPage /> }, { path: 'accounts', element: <AccountsPage /> }, { path: 'cases/:caseId', element: <CaseWorkspacePage /> }]) },
  { path: '/patient', element: <RequireRole roles={['PATIENT']}><PatientLayout /></RequireRole>, children: [{ index: true, element: <PatientHomePage /> }, { path: 'cases/:caseId', element: <PatientCasePage /> }, { path: 'book/:caseId', element: <BookAppointmentPage /> }, { path: 'consult/:consultId', element: <PatientConsultPage /> }, { path: 'help/:caseId', element: <BarrierFlowPage /> }, { path: 'settings', element: <PatientSettingsPage /> }, { path: 'journey', element: <PatientJourneyPage /> }] },
  { path: '*', element: <Navigate to="/" replace /> },
]);
