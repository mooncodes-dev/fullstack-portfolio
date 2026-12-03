import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 계절 사진 블로그",
  description: "계절마다 찍은 사진과 이야기를 블로그에 쓰고, 사진을 파일로 업로드할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
