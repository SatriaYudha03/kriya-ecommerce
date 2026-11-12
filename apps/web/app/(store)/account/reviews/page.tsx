import { MyReviews } from "@/components/kriya/aftersales/my-reviews";

export const metadata = {
  title: "Ulasan Saya | Kriya",
};

export default function AccountReviewsPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-8 space-y-6">
      <MyReviews />
    </div>
  );
}
