import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 치즈 전문 블로그",
  description: "수제 치즈 만들기와 숙성 기록을 블로그에 쓰고, 치즈 사진을 파일로 업로드할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
