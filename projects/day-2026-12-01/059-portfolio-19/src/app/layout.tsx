import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "보컬 포트폴리오",
  description: "녹음한 보컬과 커버곡을 정리하고, 곡 이름으로 검색할 수 있다. 방문자가 보컬에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
