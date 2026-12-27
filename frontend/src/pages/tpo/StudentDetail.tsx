import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { CompanyFitList } from "../../components/CompanyFitList";
import { StudentOverview } from "../../components/StudentOverview";
import { Async, Badge, Card, ErrorState, PageHeader, SectionTitle } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { studentApi } from "../../services";

export default function StudentDetail() {
  const { id } = useParams();
  const sid = Number(id);
  const state = useAsync(() => studentApi.get(sid), [sid]);
  if (!Number.isInteger(sid) || sid <= 0) return <ErrorState message="Invalid student id" />;
  return (
    <>
      <Link to="/tpo/students" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-600"><ArrowLeft className="h-4 w-4" />Back to students</Link>
      <Async state={state}>
        {(s) => (
          <>
            <PageHeader title={s.name} subtitle={`${s.student_id} · ${s.department} · Batch ${s.batch} · Semester ${s.semester} · CGPA ${s.cgpa.toFixed(2)}`} action={<Badge tone="blue">Decision support — final decisions rest with the placement cell</Badge>} />
            <StudentOverview studentId={s.id} detailed />
            <Card className="mt-6"><SectionTitle title="Company eligibility & fit" subtitle="Where this student could be shortlisted today" /><CompanyFitList studentId={s.id} linkToCompany /></Card>
          </>
        )}
      </Async>
    </>
  );
}
