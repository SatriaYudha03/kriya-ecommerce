"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { useSearch } from "@/lib/queries";
import { ProductCard } from "@/components/kriya/product-card";
import { ProductGridSkeleton } from "@/components/kriya/product-grid";
import { EmptyState } from "@/components/kriya/empty-state";
import { useLanguage } from "@/components/kriya/language-provider";

function SearchResults() {
  const { t } = useLanguage();
  const searchParams = useSearchParams();
  const q = searchParams.get("q") || "";
  const { data, isLoading } = useSearch(q);

  if (!q.trim()) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-20 text-center text-neutral-500">
        {t("search.prompt")}
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-8">
        <h1 className="mb-6 text-2xl font-semibold text-neutral-900">{t("search.loading", { q })}</h1>
        <ProductGridSkeleton count={8} />
      </div>
    );
  }

  if (!data || data.data.length === 0) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-20">
        <EmptyState title={t("search.empty.title")} hint={t("search.empty.hint", { q })} />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="mb-6 text-2xl font-semibold tracking-tight text-neutral-900">
        {t("search.title", { q })}
      </h1>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4 lg:gap-8">
        {data.data.map((item) => (
          <ProductCard key={item.slug} product={item} />
        ))}
      </div>
    </div>
  );
}

function SearchFallback() {
  const { t } = useLanguage();
  return <div className="p-20 text-center">{t("search.suspense")}</div>;
}

export default function SearchPage() {
  return (
    <Suspense fallback={<SearchFallback />}>
      <SearchResults />
    </Suspense>
  );
}
