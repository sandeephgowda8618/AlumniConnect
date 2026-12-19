import RoleGuard from '@/components/RoleGuard';
import Sidebar from '@/components/Sidebar';
import { RoleCode } from '@/types';

/** The frame shared by every signed-in page: role check, navigation and content column. */
export default function Portal({ role, children }: { role: RoleCode; children: React.ReactNode }) {
  return (
    <RoleGuard role={role}>
      <div className="flex flex-1">
        <Sidebar role={role} />
        <main className="min-w-0 flex-1 px-4 pb-28 pt-8 sm:px-8 md:pb-12 lg:px-10">
          <div className="mx-auto max-w-6xl">{children}</div>
        </main>
      </div>
    </RoleGuard>
  );
}
