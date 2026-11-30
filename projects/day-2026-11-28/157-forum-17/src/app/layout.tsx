import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "지역 맛집 포럼",
  description: "동네 맛집과 메뉴를 공유하고, 가게 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
