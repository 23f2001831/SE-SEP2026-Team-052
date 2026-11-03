import { Construction, type LucideIcon } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Empty } from "../components/ui/empty";

/** Stand-in for screens that are built in later milestones. */
export function Placeholder({ eyebrow, title, icon }: { eyebrow: string; title: string; icon: LucideIcon }) {
  return (
    <Layout>
      <PageHeader eyebrow={eyebrow} title={title} icon={icon} />
      <Empty icon={Construction} title="Coming soon">This screen is part of the skeleton and is built in a later milestone.</Empty>
    </Layout>
  );
}
