import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "향수 샘플 상점",
  description: "향수 샘플과 디스커버리 세트를 판매하고, 방문자가 상품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
