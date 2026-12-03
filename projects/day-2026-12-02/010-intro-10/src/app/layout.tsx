import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 마술 취미 소개 페이지",
  description: "배우는 마술 트릭과 공연 경험을 소개하고, 트릭 이름으로 검색할 수 있다. 방문자가 트릭에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
