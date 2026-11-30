import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 다이어리 꾸미기 소개 페이지",
  description: "다이어리 꾸미기와 스티커 컬렉션을 소개하고, 다이어리 사진을 파일로 업로드할 수 있다. 방문자가 꾸미기 아이디어에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
