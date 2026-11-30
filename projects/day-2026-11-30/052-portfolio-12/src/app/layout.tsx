import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "데이터 시각화 포트폴리오",
  description: "만든 차트와 대시보드를 올리고, 주제 이름으로 작품을 검색할 수 있다. 방문자가 작품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
