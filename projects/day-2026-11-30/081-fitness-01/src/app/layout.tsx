import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "홈트 스트레칭 기록 사이트",
  description: "홈트 스트레칭 루틴과 기록을 공유하고, 스트레칭 이름으로 기록을 검색할 수 있다. 방문자가 루틴에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
