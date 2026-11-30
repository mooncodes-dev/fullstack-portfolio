import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "체중 감량 기록 사이트",
  description: "체중 감량 식단과 운동 기록을 공유하고, 날짜별 기록을 추가·수정·삭제할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
