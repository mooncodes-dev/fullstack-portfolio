import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "맨몸운동 기록 사이트",
  description: "맨몸운동 루틴과 횟수 기록을 공유하고, 운동 이름으로 기록을 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
