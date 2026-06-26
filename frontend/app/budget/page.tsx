import { serverFetch } from "@/lib/server-api";
import { BudgetClient } from "./BudgetClient";
import type { Category } from "@/lib/types";

export default async function BudgetPage() {
  const categories = await serverFetch<Category[]>("/categories") ?? [];
  return <BudgetClient categories={categories} />;
}
