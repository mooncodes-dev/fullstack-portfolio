import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 볼더링 기록 페이지",
  description: "클라이밍 루트와 완등 기록을 공유하고, 루트 이름으로 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
