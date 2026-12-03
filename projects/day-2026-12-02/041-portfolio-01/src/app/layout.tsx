import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "일러스트 작업실 포트폴리오",
  description: "일러스트 작업물과 작업 과정을 소개하고, 작품 이름으로 검색할 수 있다. 방문자가 작품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
