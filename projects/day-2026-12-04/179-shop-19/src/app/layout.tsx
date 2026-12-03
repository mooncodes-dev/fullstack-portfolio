import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "식물 키트 온라인 상점",
  description: "식물 키트와 씨앗을 파는 상점으로, 방문자가 상품에 좋아요를 누를 수 있다. 식물 이름으로 상품을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
