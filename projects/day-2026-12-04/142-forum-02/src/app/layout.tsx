import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "제로 웨이스트 포럼 사이트",
  description: "제로 웨이스트 생활과 쓰레기 줄이기 팁을 나누는 포럼으로, 실천 사진을 파일로 업로드할 수 있다. 방문자가 게시글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
