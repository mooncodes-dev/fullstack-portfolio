import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "눈 건강 운동 페이지",
  description: "눈의 피로를 푸는 운동과 휴식법을 공유하고, 운동 이름으로 검색할 수 있다. 방문자가 운동에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
