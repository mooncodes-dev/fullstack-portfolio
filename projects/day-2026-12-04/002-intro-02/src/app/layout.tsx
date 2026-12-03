import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "귀농한 도시인의 자기소개 페이지",
  description: "도시를 떠나 귀농한 사람의 농사 생활과 텃밭 이야기를 소개하고, 작물 사진을 파일로 업로드할 수 있다. 방문자가 이야기에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
