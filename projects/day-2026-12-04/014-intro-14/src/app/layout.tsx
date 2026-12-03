import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "다이어리 꾸미기 취미인의 자기소개 페이지",
  description: "다이어리 꾸미기 취미인의 스티커와 손글씨 페이지를 소개하고, 다이어리 사진을 파일로 업로드할 수 있다. 방문자가 페이지에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
