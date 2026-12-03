import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "미식 여행 일지",
  description: "지역 맛집 중심 미식 여행 기록을 공유하고, 맛집 이름으로 검색할 수 있다. 방문자가 여행기에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
