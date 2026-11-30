import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "허리 건강 운동 페이지",
  description: "허리 건강을 위한 운동과 자세를 정리하고, 운동 사진을 파일로 업로드할 수 있다. 방문자가 운동에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
