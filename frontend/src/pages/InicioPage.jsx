import { useAuth } from '../context/useAuth';
import { ROLES } from '../constants/roles';
import DashboardPage from './DashboardPage';
import InicioAdminPage from './InicioAdminPage';

/** Cada rol ve su propio inicio: el admin, el panel de administración; el personal de salud, su espacio clínico. */
export default function InicioPage() {
  const { user } = useAuth();
  return user?.rol === ROLES.ADMIN ? <InicioAdminPage /> : <DashboardPage />;
}
