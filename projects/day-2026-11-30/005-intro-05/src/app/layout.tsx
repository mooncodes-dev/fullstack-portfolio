import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 그림 일기 소개 페이지",
  description: "매일 그린 그림 일기를 소개하고, 그림을 파일로 업로드할 수 있다. 방문자가 그림 일기에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
