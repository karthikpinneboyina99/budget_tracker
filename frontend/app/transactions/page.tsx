import { serverFetch } from "@/lib/server-api";
import { TransactionsClient } from "./TransactionsClient";
import type { Category } from "@/lib/types";

export default async function TransactionsPage() {
  const categories = await serverFetch<Category[]>("/categories") ?? [];
  return <TransactionsClient initialCategories={categories} />;
}
