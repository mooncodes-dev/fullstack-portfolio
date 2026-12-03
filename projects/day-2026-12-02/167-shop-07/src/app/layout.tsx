import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "자전거 부품 상점",
  description: "자전거 부품 상품과 호환 정보를 소개하고, 부품 이름으로 검색할 수 있다. 방문자가 상품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
