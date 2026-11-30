import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "헬스장 운동 루틴 사이트",
  description: "헬스장 부위별 운동 루틴을 공유하고, 운동 이름으로 루틴을 검색할 수 있다. 방문자가 루틴에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
