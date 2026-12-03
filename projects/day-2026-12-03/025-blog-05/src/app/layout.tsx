import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "세계 맥주 전문 블로그",
  description: "세계 각국의 맥주와 양조장 이야기를 블로그에 쓰고, 맥주 사진을 파일로 업로드할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
