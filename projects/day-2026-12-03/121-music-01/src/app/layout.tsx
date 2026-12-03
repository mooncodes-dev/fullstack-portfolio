import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "스윙 재즈 추천 플랫폼",
  description: "스윙 재즈 명반과 연주자를 추천하고, 방문자가 곡에 좋아요를 누를 수 있다. 연주자 이름으로 곡을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
