import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 플로리스트 일상 소개 페이지",
  description: "플로리스트로 일하는 일상과 꽃다발 작품을 소개하고, 꽃 이름으로 작품을 검색할 수 있다. 방문자가 꽃다발에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
