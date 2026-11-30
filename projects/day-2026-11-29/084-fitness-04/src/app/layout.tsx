import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "주말 가족 운동 페이지",
  description: "가족과 함께 하는 주말 운동과 놀이를 기록하고, 운동 사진을 파일로 업로드할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
