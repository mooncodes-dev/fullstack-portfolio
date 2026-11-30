import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "판소리 감상 페이지",
  description: "좋아하는 판소리 대목과 소리꾼을 기록하고, 대목 이름으로 검색할 수 있다. 방문자가 대목에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
