import { serverFetch } from "@/lib/server-api";
import { DashboardClient } from "@/components/DashboardClient";
import type { DashboardSummary, DashboardTrends, PeopleStats } from "@/lib/types";

export default async function DashboardPage() {
  const [summary, trends, people] = await Promise.all([
    serverFetch<DashboardSummary>("/dashboard/summary"),
    serverFetch<DashboardTrends>("/dashboard/trends?months=6"),
    serverFetch<PeopleStats>("/dashboard/people?other_only=true"),
  ]);

  return <DashboardClient summary={summary} trends={trends} people={people} />;
}
