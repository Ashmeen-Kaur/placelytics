import { EmptyState, PageHeader } from "../../components/ui";
import { StudentOverview } from "../../components/StudentOverview";
import { useAuth } from "../../hooks/useAuth";

export default function StudentDashboard() {
  const { user } = useAuth();
  if (!user?.student_pk) return <EmptyState title="No student profile is linked to this account" hint="Ask your TPO to link your account to a student record." />;
  return (
    <>
      <PageHeader title={`Welcome, ${user.name.split(" ")[0]}`} subtitle="Your placement readiness, explained." />
      <StudentOverview studentId={user.student_pk} />
    </>
  );
}
